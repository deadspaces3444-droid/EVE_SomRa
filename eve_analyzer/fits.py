"""Генератор фитов PvP / PvE."""
from __future__ import annotations
from .models import Fit
from .data import SHIPS, PVP_FITS, PVE_FITS


class FitGenerator:
    """Подбирает и адаптирует фиты под режим и разведданные."""

    def get_fit(self, ship: str, mode: str, variant: str | None = None) -> Fit | None:
        """Вернуть фит для корабля и режима. variant — точное название, иначе первый подходящий."""
        db = PVP_FITS if mode.lower() == "pvp" else PVE_FITS
        if ship in db:
            if variant:
                for f in db.values():
                    if f.ship == ship and variant.lower() in f.variant.lower():
                        return f
            return db[ship]
        # Если нет точного — вернуть ближайший по классу
        return self._closest_fit(ship, mode)

    def _closest_fit(self, ship: str, mode: str) -> Fit | None:
        db = PVP_FITS if mode.lower() == "pvp" else PVE_FITS
        target = SHIPS.get(ship)
        if not target:
            return None
        # Ищем фит того же класса
        for f in db.values():
            s = SHIPS.get(f.ship)
            if s and s.ship_class == target.ship_class:
                return f
        # Иначе первый из базы
        return next(iter(db.values()), None)

    def list_ships(self, mode: str | None = None) -> list[str]:
        if mode == "pvp":
            return sorted(PVP_FITS.keys())
        if mode == "pve":
            return sorted(PVE_FITS.keys())
        return sorted(set(PVP_FITS.keys()) | set(PVE_FITS.keys()))

    def list_variants(self, ship: str, mode: str) -> list[str]:
        db = PVP_FITS if mode.lower() == "pvp" else PVE_FITS
        return [f.variant for f in db.values() if f.ship == ship]

    def adapt_to_enemy(self, fit: Fit, enemy_damage_type: str, enemy_weapon: str) -> Fit:
        """Адаптирует фит под врага: меняет харденеры/риги под тип урона."""
        import copy
        f = copy.deepcopy(fit)
        # Добавляем рекомендацию по резистам
        if enemy_damage_type:
            note = f"Адаптация под врага ({enemy_damage_type} урон): поставь {enemy_damage_type} Hardener II вместо универсального, риги Anti-{enemy_damage_type} Screen Reinforcer."
            if note not in f.notes:
                f.notes.insert(0, note)
        if enemy_weapon:
            note2 = f"Контрь {enemy_weapon}: держи дистанцию вне оптимала врага, используй EWAR."
            if note2 not in f.notes:
                f.notes.insert(1, note2)
        return f

    def compare(self, fits: list[Fit]) -> dict:
        """Сравнение фитов: DPS/EHP/цена."""
        return {
            "fits": [
                {"ship": f.ship, "variant": f.variant, "mode": f.mode, "dps": f.dps, "ehp": f.ehp, "price": f.price_isk}
                for f in fits
            ],
            "best_dps": max(fits, key=lambda x: x.dps).ship if fits else None,
            "best_ehp": max(fits, key=lambda x: x.ehp).ship if fits else None,
            "cheapest": min(fits, key=lambda x: x.price_isk).ship if fits else None,
        }

    def budget_fit(self, ship: str, mode: str, max_price: float) -> Fit | None:
        """Подобрать фит в бюджет (упрощённо: вернуть базовый, если дороже — пометить)."""
        f = self.get_fit(ship, mode)
        if f and f.price_isk > max_price:
            import copy
            f = copy.deepcopy(f)
            f.notes.insert(0, f"⚠️ Цена {f.price_isk/1e6:.0f}M превышает бюджет {max_price/1e6:.0f}M. Рассмотри T1-модули.")
        return f
