"""Headless tests for desktop UI's pure data helpers."""
import sys
import ast
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from desktop_app import damage_percentages, chart_bars
from eve_analyzer import BattleAnalyzer, load_demo_battle


def test_damage_percentages():
    parts = damage_percentages({"Thermal": 20, "EM": 30, "Kinetic": 50})
    assert parts[0] == ("Kinetic", 50.0)
    assert abs(sum(p for _, p in parts) - 100) < 0.001
    print("✓ test_damage_percentages")


def test_empty_damage():
    assert damage_percentages({}) == []
    assert chart_bars({}) == []
    print("✓ test_empty_damage")


def test_chart_data():
    bars = chart_bars({"Thermal": 10, "EM": 20})
    assert bars[0][0] == "EM" and bars[0][1] == 1.0
    assert all(len(x) == 3 for x in bars)
    print("✓ test_chart_data")


def test_demo_fits_ready_for_desktop():
    result = BattleAnalyzer().analyze(load_demo_battle())
    assert result.suggested_fits
    assert all(f.dna_string for f in result.suggested_fits)
    print("✓ test_demo_fits_ready_for_desktop")


def test_statusbar_initialized_before_tabs():
    source = (Path(__file__).parent.parent / "desktop_app.py").read_text(encoding="utf-8")
    module = ast.parse(source)
    window = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == "MainWindow")
    init = next(n for n in window.body if isinstance(n, ast.FunctionDef) and n.name == "__init__")
    calls = [n.value.func.attr for n in init.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)]
    assert calls.index("_statusbar") < calls.index("_build_main")
    print("✓ test_statusbar_initialized_before_tabs")


if __name__ == "__main__":
    test_damage_percentages()
    test_empty_damage()
    test_chart_data()
    test_demo_fits_ready_for_desktop()
    test_statusbar_initialized_before_tabs()
    print("\nВсе desktop-helper тесты пройдены!")
