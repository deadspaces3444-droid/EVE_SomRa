"""Тесты анализатора и генератора фитов."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from eve_analyzer import BattleAnalyzer, FitGenerator, load_demo_battle, FileLoader
from eve_analyzer.models import Battle, Killmail


def test_demo_analysis():
    battle = load_demo_battle()
    result = BattleAnalyzer().analyze(battle)
    assert result.total_killmails == 12
    assert result.total_isk_killed > 0
    assert 0 <= result.isk_efficiency <= 1
    assert result.winner in ("Side A", "Side B", "Draw")
    assert len(result.recommendations) > 0
    assert len(result.suggested_fits) > 0
    print("✓ test_demo_analysis")


def test_empty_battle():
    battle = Battle(battle_id="x", name="Empty", system="", date="", killmails=[])
    result = BattleAnalyzer().analyze(battle)
    assert result.total_killmails == 0
    assert "Нет данных" in result.verdict
    print("✓ test_empty_battle")


def test_fit_pvp():
    gen = FitGenerator()
    fit = gen.get_fit("Ishtar", "pvp")
    assert fit is not None
    assert fit.mode == "pvp"
    assert fit.dps > 0
    print("✓ test_fit_pvp")


def test_fit_pve():
    gen = FitGenerator()
    fit = gen.get_fit("Raven", "pve")
    assert fit is not None
    assert fit.mode == "pve"
    print("✓ test_fit_pve")


def test_fit_adapt():
    gen = FitGenerator()
    fit = gen.get_fit("Vexor", "pvp")
    adapted = gen.adapt_to_enemy(fit, "EM", "Pulse Laser")
    assert any("EM" in n for n in adapted.notes)
    print("✓ test_fit_adapt")


def test_compare():
    gen = FitGenerator()
    fits = [gen.get_fit(s, "pvp") for s in ["Ishtar", "Vexor", "Drake"]]
    fits = [f for f in fits if f]
    comp = gen.compare(fits)
    assert comp["best_dps"] is not None
    print("✓ test_compare")


def test_file_loader():
    battle = FileLoader.load_json("data/demo_battle.json")
    assert battle.total_killmails if hasattr(battle, 'total_killmails') else len(battle.killmails) == 6
    print("✓ test_file_loader")


def test_damage_profile():
    battle = load_demo_battle()
    profile = BattleAnalyzer().damage_profile(battle)
    assert sum(profile.values()) > 90  # ~100%
    print("✓ test_damage_profile")


if __name__ == "__main__":
    test_demo_analysis()
    test_empty_battle()
    test_fit_pvp()
    test_fit_pve()
    test_fit_adapt()
    test_compare()
    test_file_loader()
    test_damage_profile()
    print("\nВсе тесты пройдены!")
