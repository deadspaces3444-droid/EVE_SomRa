"""Анализатор итогов боя EVE Online."""
from __future__ import annotations
from collections import Counter, defaultdict
from .models import Battle, Killmail, AnalysisResult, Fit
from .data import SHIPS, PVP_FITS, PVE_FITS, DAMAGE_TYPES


class BattleAnalyzer:
    """Анализирует бой: ISK, урон, состав флотов, рекомендации."""

    def analyze(self, battle: Battle) -> AnalysisResult:
        kms = battle.killmails
        if not kms:
            return AnalysisResult(
                battle_id=battle.battle_id, battle_name=battle.name,
                total_killmails=0, total_isk_killed=0, total_isk_lost=0,
                isk_efficiency=0, winner="Draw",
                verdict="Нет данных — добавьте киллмейлы.",
                recommendations=["Добавьте хотя бы один киллмейл для анализа."],
            )

        # ISK
        total_isk = sum(k.victim_isk for k in kms)
        # Стороны: если заданы списки, делим; иначе — все потери считаются "потерянными", убийства — по атакующим
        side_a_isk = sum(k.victim_isk for k in kms if k.victim_name in battle.side_a_names)
        side_b_isk = sum(k.victim_isk for k in kms if k.victim_name in battle.side_b_names)
        if not battle.side_a_names and not battle.side_b_names:
            # Без деления: efficiency = 0.5, winner по числу киллов
            side_a_isk = total_isk / 2
            side_b_isk = total_isk / 2

        total_killed = max(side_a_isk, side_b_isk)
        total_lost = min(side_a_isk, side_b_isk)
        efficiency = total_killed / total_isk if total_isk > 0 else 0
        winner = "Side A" if side_a_isk < side_b_isk else ("Side B" if side_b_isk < side_a_isk else "Draw")
        # Победитель — тот, кто потерял меньше
        if side_a_isk == side_b_isk:
            winner = "Draw"

        # Урон по типам
        dmg_by_type = Counter()
        dmg_by_weapon = Counter()
        for k in kms:
            if k.damage_type:
                dmg_by_type[k.damage_type] += k.damage_done
            if k.weapon_type:
                dmg_by_weapon[k.weapon_type] += k.damage_done

        # Потери по кораблям и классам
        losses_by_ship = Counter(k.victim_ship for k in kms)
        losses_by_class = Counter()
        kills_by_ship = Counter(k.attacker_ship for k in kms)
        for k in kms:
            ship = SHIPS.get(k.victim_ship)
            cls = ship.ship_class if ship else "unknown"
            losses_by_class[cls] += 1

        # Топ атакующих / жертв
        attacker_stats = defaultdict(lambda: {"damage": 0, "kills": 0, "isk_killed": 0})
        victim_stats = defaultdict(lambda: {"losses": 0, "isk_lost": 0})
        for k in kms:
            a = attacker_stats[k.attacker_name]
            a["damage"] += k.damage_done
            a["kills"] += 1
            a["isk_killed"] += k.victim_isk
            v = victim_stats[k.victim_name]
            v["losses"] += 1
            v["isk_lost"] += k.victim_isk

        top_attackers = sorted(
            [{"name": n, **s} for n, s in attacker_stats.items()],
            key=lambda x: x["damage"], reverse=True,
        )[:10]
        top_victims = sorted(
            [{"name": n, **s} for n, s in victim_stats.items()],
            key=lambda x: x["isk_lost"], reverse=True,
        )[:10]

        avg_ship_value = total_isk / len(kms) if kms else 0

        # Рекомендации
        recommendations = self._recommendations(
            battle, kms, dmg_by_type, dmg_by_weapon, losses_by_class, losses_by_ship, efficiency
        )

        # Предлагаемые фиты
        suggested = self._suggest_fits(battle, dmg_by_type, losses_by_class)

        # Вердикт
        verdict = self._verdict(winner, efficiency, total_isk, len(kms), losses_by_class)

        return AnalysisResult(
            battle_id=battle.battle_id,
            battle_name=battle.name,
            total_killmails=len(kms),
            total_isk_killed=total_killed,
            total_isk_lost=total_lost,
            isk_efficiency=efficiency,
            winner=winner,
            damage_by_type=dict(dmg_by_type),
            damage_by_weapon=dict(dmg_by_weapon),
            losses_by_ship=dict(losses_by_ship),
            losses_by_class=dict(losses_by_class),
            kills_by_ship=dict(kills_by_ship),
            top_attackers=top_attackers,
            top_victims=top_victims,
            avg_ship_value=avg_ship_value,
            recommendations=recommendations,
            suggested_fits=suggested,
            verdict=verdict,
        )

    def _recommendations(self, battle, kms, dmg_by_type, dmg_by_weapon, losses_by_class, losses_by_ship, efficiency) -> list[str]:
        recs = []
        total_dmg = sum(dmg_by_type.values()) or 1

        # Доминирующий тип урона
        if dmg_by_type:
            top_type, top_val = max(dmg_by_type.items(), key=lambda x: x[1])
            pct = top_val / total_dmg * 100
            if pct > 40:
                recs.append(f"Доминирующий тип урона: {top_type} ({pct:.0f}%). Рекомендуется ставить харденеры именно под {top_type} (например, {top_type} Hardener II / Anti-{top_type} Screen Reinforcer).")
            else:
                recs.append(f"Урон распределён равномерно: {', '.join(f'{k} {v/total_dmg*100:.0f}%' for k, v in dmg_by_type.most_common())}. Ставь универсальные Invulnerability Field II.")

        # Доминирующее оружие
        if dmg_by_weapon:
            top_w, top_wv = max(dmg_by_weapon.items(), key=lambda x: x[1])
            total_w = sum(dmg_by_weapon.values()) or 1
            if top_wv / total_w > 0.35:
                recs.append(f"Основное оружие врага: {top_w}. Контрь: держи дистанцию от {top_w} и ставь резисты под его урон.")

        # Потери по классам
        if losses_by_class:
            top_cls, top_cnt = max(losses_by_class.items(), key=lambda x: x[1])
            total_losses = sum(losses_by_class.values())
            if top_cnt / total_losses > 0.5:
                recs.append(f"Половина потерь — {top_cls}. Пересмотри состав флота: добавь логистов или смени класс кораблей.")

        # ISK efficiency
        if efficiency < 0.4:
            recs.append("ISK efficiency низкая (<40%). Флот теряет больше, чем убивает. Рекомендуется: 1) избегать боя на невыгодных условиях, 2) добавить EWAR (ECM/нейтрализаторы), 3) пересмотреть фиты на более дешёвые/танковые.")
        elif efficiency > 0.7:
            recs.append("Отличная ISK efficiency (>70%). Текущая тактика работает — сохрани состав и фиты.")

        # Капиталы
        if losses_by_class.get("capital", 0) > 0:
            recs.append("В бою участвовали капиталы. Проверь: есть ли у флота дреды/файтеры для их контрa, и не оставляй кариеры без логистов.")

        # Дроны
        drone_dmg = dmg_by_weapon.get("Drone", 0) + dmg_by_weapon.get("Fighter", 0)
        if drone_dmg / (sum(dmg_by_weapon.values()) or 1) > 0.3:
            recs.append("Много урона от дронов. Рекомендуется: Smartbomb / Drone Link / держи дронов врага под контролем, ставь Drone Damage Amplifier на своих.")

        # Фрегаты/тагл
        if losses_by_class.get("frigate", 0) >= 3:
            recs.append("Много потерь фрегатов — вероятно, не хватает тагла. Добавь Malice/Taranis с scram+web.")

        if not recs:
            recs.append("Бой сбалансирован. Продолжай в том же духе, но следи за типами урона врага.")
        return recs

    def _suggest_fits(self, battle, dmg_by_type, losses_by_class) -> list[Fit]:
        """Подбирает фиты на основе анализа боя."""
        suggestions = []
        # Если потери в основном крейсеры/БК — предложить Vexor/Ishtar/Drake
        # Если линкоры — Raven/Machariel
        # Если капиталы — Archon
        # Всегда предложить 2 PvP + 1 PvE для сравнения
        top_classes = [c for c, _ in sorted(losses_by_class.items(), key=lambda x: -x[1])[:2]]

        # PvP предложения
        if "capital" in top_classes:
            suggestions.append(PVP_FITS["Archon"])
        if "battleship" in top_classes:
            suggestions.append(PVP_FITS["Machariel"])
            suggestions.append(PVP_FITS["Raven"])
        if "battlecruiser" in top_classes or "cruiser" in top_classes:
            suggestions.append(PVP_FITS["Vexor"])
            suggestions.append(PVP_FITS["Ishtar"])
            suggestions.append(PVP_FITS["Drake"])
        if "frigate" in top_classes:
            suggestions.append(PVP_FITS["Crow"])
            suggestions.append(PVP_FITS["Malice"])

        # PvE для сравнения (всегда)
        suggestions.append(PVE_FITS["Ishtar"])
        suggestions.append(PVE_FITS["Dominix"])

        # Дедуп по кораблю+варианту
        seen = set()
        uniq = []
        for f in suggestions:
            key = (f.ship, f.variant)
            if key not in seen:
                seen.add(key)
                uniq.append(f)
        return uniq[:6]

    def _verdict(self, winner, efficiency, total_isk, n_kms, losses_by_class) -> str:
        isk_str = f"{total_isk/1e9:.2f}B" if total_isk >= 1e9 else f"{total_isk/1e6:.0f}M"
        if n_kms == 0:
            return "Нет данных."
        if winner == "Draw":
            return f"Ничья. Общий урон {isk_str} ISK за {n_kms} киллмейлов. Эффективность {efficiency*100:.0f}%."
        return f"Победа: {winner}. Общий урон {isk_str} ISK за {n_kms} киллмейлов. ISK efficiency {efficiency*100:.0f}%."

    # ─── Статистика для отчёта ──────────────────────────────────────────────
    def fleet_composition(self, battle: Battle) -> dict:
        """Состав флота по классам."""
        comp = Counter()
        for k in battle.killmails:
            ship = SHIPS.get(k.victim_ship)
            comp[ship.ship_class if ship else "unknown"] += 1
        return dict(comp)

    def damage_profile(self, battle: Battle) -> dict:
        """Профиль урона: % по типам."""
        total = sum(k.damage_done for k in battle.killmails) or 1
        by_type = Counter()
        for k in battle.killmails:
            if k.damage_type:
                by_type[k.damage_type] += k.damage_done
        return {k: v / total * 100 for k, v in by_type.items()}
