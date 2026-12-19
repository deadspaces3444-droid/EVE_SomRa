#!/usr/bin/env python3
"""EVE Online Battle Analyzer & Fit Generator.

По умолчанию запускается ДЕСКТОПНОЕ приложение (Tkinter).
CLI-команды доступны как подкоманды.

Использование:
  python main.py                          # десктопное приложение (GUI)
  python main.py desktop                  # то же самое
  python main.py demo                     # демо-бой + анализ (текст)
  python main.py analyze --battle <id>    # анализ боя с zKillboard
  python main.py analyze --file battle.json
  python main.py fit --ship Ishtar --mode pvp
  python main.py fit --ship Raven --mode pve
  python main.py fits --mode pvp
  python main.py ships
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

from eve_analyzer import BattleAnalyzer, FitGenerator, ZKillboardFetcher, FileLoader, load_demo_battle, text_report, SHIPS, PVP_FITS, PVE_FITS
from eve_analyzer.report import format_isk, fits_comparison_text


def cmd_desktop(args):
    from desktop_app import run
    run()


def cmd_demo(args):
    battle = load_demo_battle()
    result = BattleAnalyzer().analyze(battle)
    print(text_report(result))
    gen = FitGenerator()
    fit = gen.get_fit("Ishtar", "pvp")
    if fit:
        print("\n" + "=" * 60)
        print("ПРИМЕР ФИТА (Ishtar, PvP):")
        print(fit.to_text())


def cmd_analyze(args):
    analyzer = BattleAnalyzer()
    battle = None
    if args.file:
        p = Path(args.file)
        if p.suffix == ".json":
            battle = FileLoader.load_json(p)
        elif p.suffix == ".csv":
            battle = FileLoader.load_csv(p)
        else:
            print(f"Неподдерживаемый формат: {p.suffix}")
            sys.exit(1)
    elif args.battle:
        fetcher = ZKillboardFetcher()
        print(f"Загружаю бой {args.battle} с zKillboard...")
        battle = fetcher.fetch_battle(args.battle)
        if not battle:
            print("Не удалось загрузить бой. Проверьте ID.")
            sys.exit(1)
    elif args.demo:
        battle = load_demo_battle()
    else:
        print("Укажите --battle, --file или --demo")
        sys.exit(1)

    result = analyzer.analyze(battle)
    print(text_report(result))

    if args.json:
        out = Path(args.json)
        out.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON сохранён: {out}")

    if args.fit:
        gen = FitGenerator()
        top_type = max(result.damage_by_type.items(), key=lambda x: x[1])[0] if result.damage_by_type else ""
        top_weapon = max(result.damage_by_weapon.items(), key=lambda x: x[1])[0] if result.damage_by_weapon else ""
        fit = gen.get_fit(args.fit, args.mode or "pvp")
        if fit:
            fit = gen.adapt_to_enemy(fit, top_type, top_weapon)
            print("\n" + "=" * 60)
            print(f"ФИТ ПОД ВРАГА ({top_type} / {top_weapon}):")
            print(fit.to_text())


def cmd_fit(args):
    gen = FitGenerator()
    fit = gen.get_fit(args.ship, args.mode, args.variant)
    if not fit:
        print(f"Фит для {args.ship} ({args.mode}) не найден.")
        print(f"Доступные корабли: {', '.join(gen.list_ships(args.mode))}")
        sys.exit(1)
    if args.enemy_type or args.enemy_weapon:
        fit = gen.adapt_to_enemy(fit, args.enemy_type or "", args.enemy_weapon or "")
    print(fit.to_text())
    if args.json:
        Path(args.json).write_text(json.dumps(fit.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON сохранён: {args.json}")


def cmd_fits(args):
    db = PVP_FITS if args.mode == "pvp" else PVE_FITS
    print(f"Все фиты {args.mode.upper()} ({len(db)}):")
    print("-" * 60)
    for ship, fit in sorted(db.items()):
        print(f"  {ship:<15} {fit.variant:<40} DPS {fit.dps:>5.0f}  EHP {fit.ehp:>6.0f}  {format_isk(fit.price_isk)}")


def cmd_ships(args):
    print(f"Корабли в базе ({len(SHIPS)}):")
    print("-" * 70)
    print(f"{'Корабль':<15} {'Класс':<15} {'Раса':<10} {'Роль'}")
    for s in sorted(SHIPS.values(), key=lambda x: (x.ship_class, x.name)):
        print(f"{s.name:<15} {s.ship_class:<15} {s.race:<10} {s.role}")


def cmd_compare(args):
    gen = FitGenerator()
    fits = []
    for ship in args.ships:
        f = gen.get_fit(ship, args.mode)
        if f:
            fits.append(f)
    if not fits:
        print("Не найдено фитов.")
        return
    print(fits_comparison_text(fits))
    comp = gen.compare(fits)
    print(f"\nЛучший DPS: {comp['best_dps']} | Лучший EHP: {comp['best_ehp']} | Самый дешёвый: {comp['cheapest']}")


def main(argv=None):
    # Без аргументов — десктопное приложение
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        cmd_desktop(None)
        return

    parser = argparse.ArgumentParser(description="EVE Online Battle Analyzer & Fit Generator")
    sub = parser.add_subparsers(dest="command", required=True)

    p_desktop = sub.add_parser("desktop", help="Десктопное приложение (GUI, по умолчанию)")
    p_desktop.set_defaults(func=cmd_desktop)

    p_demo = sub.add_parser("demo", help="Демо-бой и анализ (текст)")
    p_demo.set_defaults(func=cmd_demo)

    p_an = sub.add_parser("analyze", help="Анализ боя (текст)")
    p_an.add_argument("--battle", help="ID боя на zKillboard")
    p_an.add_argument("--file", help="JSON/CSV файл с киллмейлами")
    p_an.add_argument("--demo", action="store_true", help="Использовать демо-данные")
    p_an.add_argument("--json", help="Сохранить результат в JSON")
    p_an.add_argument("--fit", help="Подобрать фит корабля под врага (например Ishtar)")
    p_an.add_argument("--mode", default="pvp", choices=["pvp", "pve"])
    p_an.set_defaults(func=cmd_analyze)

    p_fit = sub.add_parser("fit", help="Получить фит (текст)")
    p_fit.add_argument("--ship", required=True, help="Название корабля (Ishtar, Raven, ...)")
    p_fit.add_argument("--mode", default="pvp", choices=["pvp", "pve"])
    p_fit.add_argument("--variant", help="Вариант фита (подстрока)")
    p_fit.add_argument("--enemy-type", help="Тип урона врага (EM/Thermal/Kinetic/Explosive)")
    p_fit.add_argument("--enemy-weapon", help="Оружие врага")
    p_fit.add_argument("--json", help="Сохранить в JSON")
    p_fit.set_defaults(func=cmd_fit)

    p_fits = sub.add_parser("fits", help="Список всех фитов")
    p_fits.add_argument("--mode", default="pvp", choices=["pvp", "pve"])
    p_fits.set_defaults(func=cmd_fits)

    p_ships = sub.add_parser("ships", help="Список кораблей")
    p_ships.set_defaults(func=cmd_ships)

    p_cmp = sub.add_parser("compare", help="Сравнение фитов")
    p_cmp.add_argument("--ships", nargs="+", required=True)
    p_cmp.add_argument("--mode", default="pvp", choices=["pvp", "pve"])
    p_cmp.set_defaults(func=cmd_compare)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
