# EVE SomRa — Battle Analyzer & Fit Generator

**Десктопное приложение** на Python (Tkinter) для анализа итогов боёв в **EVE Online** и подбора фитов для **PvP** и **PvE**. Веб-версия удалена.

Запуск графического приложения:

- **Windows:** скачайте `EVE-SomRa.exe` в разделе Assets релиза и запустите двойным щелчком. Установка Python не требуется. Если окно не открылось, запустите `EVE-SomRa-Debug.exe` из командной строки — он покажет ошибку; GUI-версия также сохраняет лог в `%TEMP%\\EVE-SomRa-error.log`.
- **Python:** `python main.py` или `python main.py desktop` (нужен Python 3.10+ с Tkinter).

Windows `.exe` собирается автоматически GitHub Actions при выпуске версии и прикрепляется к релизу.

В приложении: отдельные вкладки анализа боя, генератора фитов, базы кораблей и справки; меню, график урона, экспорт отчётов, копирование DNA-строк, сравнение кораблей и горячие клавиши.

## Возможности

### ⚔️ Анализ боя
- Загрузка боя с **zKillboard** по Battle ID
- Загрузка киллмейлов из **JSON/CSV** файлов
- Расчёт **ISK efficiency**, победителя, общего урона
- Разбор урона по типам (EM / Thermal / Kinetic / Explosive) и оружию
- Потери по кораблям и классам (фрегаты → капиталы)
- Топ атакующих и жертв
- **Умные рекомендации**: какие харденеры ставить, как контрить оружие врага, что чинить во флоте

### 🛠️ Генератор фитов
- База из **40+ кораблей** и **19 готовых фитов**
- **PvP**: соло, малый ганг, флот, капиталы (Vexor, Ishtar, Drake, Hurricane, Raven, Machariel, Vagabond, Archon, Crow, Malice, Osprey...)
- **PvE**: миссии L3/L4, абиссалки, раттинг (Ishtar, Dominix, Raven, Golem, Machariel, Vexor, Drake, Archon)
- **Адаптация под врага**: фит автоматически подстраивается под тип урона и оружие противника
- Сравнение фитов по DPS / EHP / цене
- Экспорт в DNA-строку для импорта в игру

### 🖥️ Десктопный интерфейс
Тёмная тема, нативное окно Tkinter, четыре вкладки, интерактивная диаграмма урона, таблицы потерь и пилотов, экспорт, меню и горячие клавиши. Tkinter входит в комплект Python для Windows/macOS; в Linux при необходимости установите пакет `python3-tk`.

## Быстрый старт

```bash
# Демо-бой + анализ
python main.py demo

# Анализ боя с zKillboard
python main.py analyze --battle 12345678

# Анализ из файла
python main.py analyze --file data/demo_battle.json

# Анализ + фит под врага
python main.py analyze --demo --fit Ishtar --mode pvp

# Фиты
python main.py fit --ship Ishtar --mode pvp
python main.py fit --ship Raven --mode pve
python main.py fit --ship Vexor --mode pvp --enemy-type EM --enemy-weapon "Pulse Laser"

# Списки
python main.py ships
python main.py fits --mode pvp
python main.py fits --mode pve

# Сравнение
python main.py compare --ships Ishtar Vexor Drake Raven --mode pvp

# Десктопное приложение
python main.py
# CLI остаётся доступен отдельно:
python main.py demo
```

## Структура

```
EVE_SomRa/
├── main.py                  # GUI по умолчанию + CLI
├── desktop_app.py           # Десктопный интерфейс (Tkinter)
├── eve_analyzer/
│   ├── models.py            # Модели: Battle, Killmail, Fit, AnalysisResult
│   ├── data.py              # База кораблей, фитов, цен
│   ├── analyzer.py          # BattleAnalyzer — анализ боя
│   ├── fits.py              # FitGenerator — подбор и адаптация фитов
│   ├── fetcher.py           # zKillboard API, ESI, файлы, демо-данные
│   └── report.py            # Текстовые отчёты
├── data/
│   └── demo_battle.json     # Пример боя
└── tests/
    └── test_analyzer.py     # Тесты
```

## Формат JSON для анализа

```json
{
  "battle_id": "my-battle",
  "name": "Мой бой",
  "system": "Jita",
  "date": "2026-12-01",
  "side_a_names": ["Pilot1"],
  "side_b_names": ["Pilot2"],
  "killmails": [
    {
      "killmail_id": 1, "killmail_hash": "abc",
      "victim_id": 101, "victim_name": "Pilot1",
      "victim_ship": "Vexor", "victim_ship_type_id": 626,
      "victim_isk": 28000000,
      "attacker_id": 201, "attacker_name": "Pilot2",
      "attacker_ship": "Ishtar", "attacker_ship_type_id": 353,
      "damage_done": 45000, "weapon_type": "Drone",
      "damage_type": "Thermal", "timestamp": "2026-12-01T10:00:00Z",
      "system": "Jita"
    }
  ]
}
```

## Тесты

```bash
python tests/test_analyzer.py
python tests/test_desktop_helpers.py
```

## Требования

Python 3.10+, без внешних зависимостей.
