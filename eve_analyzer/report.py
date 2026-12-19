"""Генерация текстовых и HTML-отчётов."""
from __future__ import annotations
from .models import AnalysisResult, Fit


def format_isk(v: float) -> str:
    if v >= 1e9:
        return f"{v/1e9:.2f}B ISK"
    if v >= 1e6:
        return f"{v/1e6:.0f}M ISK"
    if v >= 1e3:
        return f"{v/1e3:.0f}K ISK"
    return f"{v:.0f} ISK"


def text_report(r: AnalysisResult) -> str:
    lines = []
    lines.append("=" * 60)
    lines.append(f"  ОТЧЁТ ПО БОЮ: {r.battle_name} ({r.battle_id})")
    lines.append("=" * 60)
    lines.append(f"Вердикт: {r.verdict}")
    lines.append(f"Киллмейлов: {r.total_killmails}")
    lines.append(f"ISK убито: {format_isk(r.total_isk_killed)} | ISK потеряно: {format_isk(r.total_isk_lost)}")
    lines.append(f"ISK efficiency: {r.isk_efficiency*100:.1f}% | Победитель: {r.winner}")
    lines.append(f"Средняя стоимость корабля: {format_isk(r.avg_ship_value)}")
    lines.append("")
    if r.damage_by_type:
        lines.append("Урон по типам:")
        total = sum(r.damage_by_type.values()) or 1
        for k, v in sorted(r.damage_by_type.items(), key=lambda x: -x[1]):
            lines.append(f"  {k}: {v} ({v/total*100:.1f}%)")
    if r.damage_by_weapon:
        lines.append("Урон по оружию:")
        for k, v in sorted(r.damage_by_weapon.items(), key=lambda x: -x[1])[:8]:
            lines.append(f"  {k}: {v}")
    if r.losses_by_ship:
        lines.append("Потери по кораблям:")
        for k, v in sorted(r.losses_by_ship.items(), key=lambda x: -x[1]):
            lines.append(f"  {k}: {v}")
    if r.losses_by_class:
        lines.append("Потери по классам:")
        for k, v in sorted(r.losses_by_class.items(), key=lambda x: -x[1]):
            lines.append(f"  {k}: {v}")
    if r.top_attackers:
        lines.append("Топ атакующих:")
        for a in r.top_attackers[:5]:
            lines.append(f"  {a['name']}: {a['damage']} урона, {a['kills']} киллов, {format_isk(a['isk_killed'])}")
    if r.top_victims:
        lines.append("Топ жертв (ISK):")
        for v in r.top_victims[:5]:
            lines.append(f"  {v['name']}: {v['losses']} потерь, {format_isk(v['isk_lost'])}")
    lines.append("")
    lines.append("РЕКОМЕНДАЦИИ:")
    for rec in r.recommendations:
        lines.append(f"  • {rec}")
    lines.append("")
    if r.suggested_fits:
        lines.append("ПРЕДЛАГАЕМЫЕ ФИТЫ:")
        for f in r.suggested_fits:
            lines.append("")
            lines.append(f.to_text())
    lines.append("")
    lines.append("=" * 60)
    return "\n".join(lines)


def fit_text(f: Fit) -> str:
    return f.to_text()


def fits_comparison_text(fits: list[Fit]) -> str:
    lines = ["Сравнение фитов:", "-" * 50]
    lines.append(f"{'Корабль':<15} {'Режим':<6} {'DPS':>8} {'EHP':>10} {'Цена':>12}")
    for f in fits:
        lines.append(f"{f.ship:<15} {f.mode:<6} {f.dps:>8.0f} {f.ehp:>10.0f} {format_isk(f.price_isk):>12}")
    return "\n".join(lines)
