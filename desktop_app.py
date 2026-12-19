#!/usr/bin/env python3
"""EVE SomRa — полноценное десктопное приложение (Tkinter, без зависимостей).

Запуск:
    python main.py            # десктоп по умолчанию
    python main.py desktop    # то же самое
    python desktop_app.py     # напрямую

Требуется только стандартная библиотека Python 3.10+ (tkinter входит в неё).
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
# Keep non-GUI helpers importable on headless machines without Tcl/Tk.
# The desktop entry point reports the missing tkinter module with installation guidance.
try:
    from tkinter import (
        Tk, Frame, Label, Button, Entry, Text, Canvas, Menu, END, BOTH, X, Y,
        LEFT, RIGHT, TOP, BOTTOM, W, E, EW, NS, filedialog, messagebox,
        ttk, StringVar, DISABLED, NORMAL, WORD, INSERT,
    )
except ImportError:
    Tk = Frame = Label = Button = Entry = Text = Canvas = Menu = None
    filedialog = messagebox = ttk = None
    _TtkFrameBase = object
else:
    _TtkFrameBase = ttk.Frame

from eve_analyzer import (
    BattleAnalyzer, FitGenerator, ZKillboardFetcher, FileLoader,
    load_demo_battle, SHIPS, PVP_FITS, PVE_FITS,
)
from eve_analyzer.report import format_isk, text_report

APP_TITLE = "EVE SomRa — Battle Analyzer & Fit Generator"
APP_VERSION = "2.0.0"

# ─── Тёмная EVE-тема ────────────────────────────────────────────────────────
BG = "#0a0e14"
PANEL = "#11161f"
PANEL2 = "#161c28"
BORDER = "#232c3d"
ACCENT = "#4da3ff"
ACCENT2 = "#ff6b4a"
GREEN = "#3ddc84"
TEXT = "#e6edf3"
MUTED = "#8b98a9"

DAMAGE_COLORS = {
    "EM": "#b388ff",
    "Thermal": "#ff7043",
    "Kinetic": "#4da3ff",
    "Explosive": "#ff5252",
    "unknown": "#8b98a9",
}


# ─── Чистые помощники (тестируются без дисплея) ──────────────────────────────
def fmt_isk(v: float) -> str:
    return format_isk(v)


def damage_percentages(damage_by_type: dict) -> list[tuple[str, float]]:
    """Список (тип, процент) отсортированный по убыванию."""
    total = sum(damage_by_type.values()) or 1
    items = [(k, v / total * 100) for k, v in damage_by_type.items()]
    return sorted(items, key=lambda x: -x[1])


def chart_bars(damage_by_type: dict) -> list[tuple[str, float, str]]:
    """Данные для столбчатой диаграммы: (подпись, значение, цвет)."""
    if not damage_by_type:
        return []
    mx = max(damage_by_type.values()) or 1
    return [
        (k, v / mx, DAMAGE_COLORS.get(k, "#4da3ff"))
        for k, v in sorted(damage_by_type.items(), key=lambda x: -x[1])
    ]


def fit_summary(fit) -> str:
    """Краткая сводка фита для таблицы сравнения."""
    return f"{fit.ship} | {fit.mode.upper()} | DPS {fit.dps:.0f} | EHP {fit.ehp:.0f} | {format_isk(fit.price_isk)}"


# ─── Столбчатая диаграмма на Canvas ─────────────────────────────────────────
_CanvasBase = Canvas if Canvas is not None else object


class BarChart(_CanvasBase):
    def __init__(self, master, height=180, **kw):
        super().__init__(master, height=height, bg=PANEL2, highlightthickness=1,
                         highlightbackground=BORDER, **kw)
        self._bars: list[tuple[str, float, str]] = []

    def set_data(self, bars: list[tuple[str, float, str]]):
        self._bars = bars
        self._draw()

    def _draw(self):
        self.delete("all")
        if not self._bars:
            self.create_text(self.winfo_width() // 2 or 300, 90,
                             text="Нет данных — выполните анализ боя",
                             fill=MUTED, font=("Segoe UI", 10))
            return
        w = self.winfo_width() or 600
        h = self.winfo_height() or 180
        pad_l, pad_b, pad_t = 50, 30, 20
        plot_w = max(w - pad_l - 10, 50)
        plot_h = max(h - pad_b - pad_t, 30)
        n = len(self._bars)
        slot = plot_w / n
        bar_w = min(slot * 0.6, 70)
        for i, (label, frac, color) in enumerate(self._bars):
            x0 = pad_l + i * slot + (slot - bar_w) / 2
            bh = max(plot_h * frac, 2)
            y0 = pad_t + plot_h - bh
            y1 = pad_t + plot_h
            self.create_rectangle(x0, y0, x0 + bar_w, y1, fill=color, outline="")
            self.create_text(x0 + bar_w / 2, y1 + 12, text=label, fill=TEXT,
                             font=("Segoe UI", 9))
            self.create_text(x0 + bar_w / 2, y0 - 8, text=f"{frac*100:.0f}%",
                             fill=MUTED, font=("Segoe UI", 8))
        self.create_line(pad_l, pad_t + plot_h, pad_l + plot_w, pad_t + plot_h,
                         fill=BORDER)


# ─── Вкладка: Анализ боя ────────────────────────────────────────────────────
class BattleTab(_TtkFrameBase):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.last_result = None
        self.last_battle = None
        self._build()

    def _build(self):
        # Панель управления
        ctrl = Frame(self, bg=PANEL, padx=10, pady=10)
        ctrl.pack(fill=X, padx=8, pady=(8, 4))
        Label(ctrl, text="Источник:", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.src_var = StringVar(value="Демо-бой (Jita Gate Camp)")
        ttk.Combobox(ctrl, textvariable=self.src_var, width=28, state="readonly",
                     values=["Демо-бой (Jita Gate Camp)", "zKillboard Battle ID", "Файл JSON / CSV"]).pack(side=LEFT, padx=(4, 8))
        Label(ctrl, text="Battle ID:", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.battle_id = Entry(ctrl, width=14, bg=PANEL2, fg=TEXT, insertbackground=TEXT)
        self.battle_id.pack(side=LEFT, padx=(4, 8))
        Button(ctrl, text="⚔️ Анализировать", bg=ACCENT, fg="white", activebackground=ACCENT,
               relief="flat", padx=12, pady=4, command=self.analyze).pack(side=LEFT, padx=4)
        Button(ctrl, text="Открыть файл…", bg=PANEL2, fg=TEXT, activebackground=PANEL2,
               relief="flat", padx=10, pady=4, command=self.open_file).pack(side=LEFT, padx=4)

        # Статистика
        stats = Frame(self, bg=PANEL, padx=10, pady=10)
        stats.pack(fill=X, padx=8, pady=4)
        self.stat_vars = {k: StringVar(value="—") for k in
                          ["kms", "isk", "eff", "winner", "avg"]}
        for i, (key, title) in enumerate([("kms", "Киллмейлов"), ("isk", "Общий ISK"),
                                          ("eff", "ISK Efficiency"), ("winner", "Победитель"),
                                          ("avg", "Средний корабль")]):
            box = Frame(stats, bg=PANEL2, padx=12, pady=8)
            box.grid(row=0, column=i, sticky=EW, padx=4)
            Label(box, textvariable=self.stat_vars[key], bg=PANEL2, fg=ACCENT,
                  font=("Segoe UI", 14, "bold")).pack()
            Label(box, text=title, bg=PANEL2, fg=MUTED, font=("Segoe UI", 9)).pack()
            stats.grid_columnconfigure(i, weight=1)

        self.verdict = Label(self, text="Выберите источник и нажмите «Анализировать».",
                             bg=PANEL, fg=TEXT, font=("Segoe UI", 11, "bold"),
                             wraplength=1000, justify="left", anchor=W, padx=10, pady=8)
        self.verdict.pack(fill=X, padx=8, pady=4)

        # Внутренние вкладки
        nb = ttk.Notebook(self)
        nb.pack(fill=BOTH, expand=True, padx=8, pady=(4, 8))
        self.nb = nb

        # — Урон
        f_dmg = Frame(nb, bg=PANEL)
        nb.add(f_dmg, text="💥 Урон")
        self.chart = BarChart(f_dmg)
        self.chart.pack(fill=X, padx=8, pady=8)
        self.dmg_tree = ttk.Treeview(f_dmg, columns=("t", "v", "p"), show="headings", height=6)
        for c, t, w in [("t", "Тип урона", 160), ("v", "Урон", 140), ("p", "%", 80)]:
            self.dmg_tree.heading(c, text=t)
            self.dmg_tree.column(c, width=w)
        self.dmg_tree.pack(fill=X, padx=8, pady=(0, 8))

        # — Потери
        f_loss = Frame(nb, bg=PANEL)
        nb.add(f_loss, text="💀 Потери")
        Label(f_loss, text="По кораблям", bg=PANEL, fg=TEXT).pack(anchor=W, padx=8, pady=(8, 0))
        self.loss_ship = ttk.Treeview(f_loss, columns=("s", "n"), show="headings", height=7)
        self.loss_ship.heading("s", text="Корабль")
        self.loss_ship.heading("n", text="Потерь")
        self.loss_ship.pack(fill=X, padx=8, pady=4)
        Label(f_loss, text="По классам", bg=PANEL, fg=TEXT).pack(anchor=W, padx=8, pady=(4, 0))
        self.loss_cls = ttk.Treeview(f_loss, columns=("s", "n"), show="headings", height=5)
        self.loss_cls.heading("s", text="Класс")
        self.loss_cls.heading("n", text="Потерь")
        self.loss_cls.pack(fill=X, padx=8, pady=4)

        # — Пилоты
        f_pil = Frame(nb, bg=PANEL)
        nb.add(f_pil, text="⭐ Пилоты")
        Label(f_pil, text="Топ атакующих", bg=PANEL, fg=TEXT).pack(anchor=W, padx=8, pady=(8, 0))
        self.top_a = ttk.Treeview(f_pil, columns=("n", "d", "k", "i"), show="headings", height=6)
        for c, t in [("n", "Пилот"), ("d", "Урон"), ("k", "Киллов"), ("i", "ISK убито")]:
            self.top_a.heading(c, text=t)
        self.top_a.pack(fill=X, padx=8, pady=4)
        Label(f_pil, text="Топ жертв (по ISK)", bg=PANEL, fg=TEXT).pack(anchor=W, padx=8, pady=(4, 0))
        self.top_v = ttk.Treeview(f_pil, columns=("n", "l", "i"), show="headings", height=6)
        for c, t in [("n", "Пилот"), ("l", "Потерь"), ("i", "ISK потеряно")]:
            self.top_v.heading(c, text=t)
        self.top_v.pack(fill=X, padx=8, pady=4)

        # — Рекомендации
        f_rec = Frame(nb, bg=PANEL)
        nb.add(f_rec, text="💡 Рекомендации")
        self.rec_text = Text(f_rec, bg=PANEL2, fg=TEXT, font=("Segoe UI", 11),
                             wrap=WORD, height=14)
        self.rec_text.pack(fill=BOTH, expand=True, padx=8, pady=8)
        self.rec_text.config(state=DISABLED)

        # — Фиты
        f_fit = Frame(nb, bg=PANEL)
        nb.add(f_fit, text="🛠️ Фиты")
        self.fit_list = ttk.Treeview(f_fit, columns=("s", "v", "m", "dps", "ehp", "p"),
                                     show="headings", height=7)
        for c, t, w in [("s", "Корабль", 110), ("v", "Вариант", 260), ("m", "Режим", 60),
                        ("dps", "DPS", 60), ("ehp", "EHP", 80), ("p", "Цена", 90)]:
            self.fit_list.heading(c, text=t)
            self.fit_list.column(c, width=w)
        self.fit_list.pack(fill=X, padx=8, pady=8)
        self.fit_list.bind("<<TreeviewSelect>>", self._show_fit)
        self.fit_text = Text(f_fit, bg=PANEL2, fg=TEXT, font=("Consolas", 10), height=12)
        self.fit_text.pack(fill=BOTH, expand=True, padx=8, pady=(0, 8))
        self.fit_text.config(state=DISABLED)
        btns = Frame(f_fit, bg=PANEL)
        btns.pack(fill=X, padx=8, pady=(0, 8))
        Button(btns, text="📋 Копировать DNA", bg=PANEL2, fg=TEXT, relief="flat",
               padx=10, pady=4, command=self.copy_dna).pack(side=LEFT, padx=4)
        Button(btns, text="💾 Экспорт отчёта…", bg=PANEL2, fg=TEXT, relief="flat",
               padx=10, pady=4, command=self.export_report).pack(side=LEFT, padx=4)

    # ── Логика ──
    def analyze(self):
        src = self.src_var.get()
        if src.startswith("zKillboard"):
            bid = self.battle_id.get().strip()
            if not bid:
                messagebox.showwarning("EVE SomRa", "Введите Battle ID с zKillboard.")
                return
            self.app.set_status(f"Загрузка боя {bid} с zKillboard…")
            threading.Thread(target=self._analyze_zkill, args=(bid,), daemon=True).start()
        elif src.startswith("Файл"):
            self.open_file()
        else:
            self._run_analysis(load_demo_battle())

    def _analyze_zkill(self, bid):
        battle = ZKillboardFetcher().fetch_battle(bid)
        if battle is None:
            self.after(0, lambda: messagebox.showerror("EVE SomRa", "Бой не найден на zKillboard."))
            self.after(0, lambda: self.app.set_status("Ошибка загрузки боя."))
            return
        self.after(0, lambda: self._run_analysis(battle))

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Открыть бой", filetypes=[("JSON/CSV", "*.json *.csv"), ("Все файлы", "*.*")])
        if not path:
            return
        try:
            p = Path(path)
            battle = FileLoader.load_json(p) if p.suffix == ".json" else FileLoader.load_csv(p)
            self._run_analysis(battle)
        except Exception as e:
            messagebox.showerror("EVE SomRa", f"Не удалось прочитать файл:\n{e}")

    def _run_analysis(self, battle):
        result = BattleAnalyzer().analyze(battle)
        self.last_result, self.last_battle = result, battle
        self.app.set_status(f"Анализ завершён: {result.battle_name} ({result.total_killmails} киллмейлов)")
        self.stat_vars["kms"].set(str(result.total_killmails))
        self.stat_vars["isk"].set(fmt_isk(result.total_isk_killed + result.total_isk_lost))
        self.stat_vars["eff"].set(f"{result.isk_efficiency*100:.0f}%")
        self.stat_vars["winner"].set(result.winner)
        self.stat_vars["avg"].set(fmt_isk(result.avg_ship_value))
        self.verdict.config(text=f"🏆 {result.verdict}")

        # Урон
        self.chart.set_data(chart_bars(result.damage_by_type))
        for row in self.dmg_tree.get_children():
            self.dmg_tree.delete(row)
        for t, pct in damage_percentages(result.damage_by_type):
            self.dmg_tree.insert("", END, values=(t, result.damage_by_type[t], f"{pct:.1f}%"))

        # Потери
        for tree, data in [(self.loss_ship, result.losses_by_ship), (self.loss_cls, result.losses_by_class)]:
            for row in tree.get_children():
                tree.delete(row)
            for k, v in sorted(data.items(), key=lambda x: -x[1]):
                tree.insert("", END, values=(k, v))

        # Пилоты
        for tree in (self.top_a, self.top_v):
            for row in tree.get_children():
                tree.delete(row)
        for a in result.top_attackers[:10]:
            self.top_a.insert("", END, values=(a["name"], a["damage"], a["kills"], fmt_isk(a["isk_killed"])))
        for v in result.top_victims[:10]:
            self.top_v.insert("", END, values=(v["name"], v["losses"], fmt_isk(v["isk_lost"])))

        # Рекомендации
        self.rec_text.config(state=NORMAL)
        self.rec_text.delete("1.0", END)
        self.rec_text.insert(INSERT, "\n\n".join(f"• {r}" for r in result.recommendations))
        self.rec_text.config(state=DISABLED)

        # Фиты
        for row in self.fit_list.get_children():
            self.fit_list.delete(row)
        for f in result.suggested_fits:
            self.fit_list.insert("", END, values=(f.ship, f.variant, f.mode.upper(),
                                                  f"{f.dps:.0f}", f"{f.ehp:.0f}", fmt_isk(f.price_isk)))
        if result.suggested_fits:
            self.fit_list.selection_set(self.fit_list.get_children()[0])
            self._show_fit()

    def _show_fit(self, _event=None):
        sel = self.fit_list.selection()
        if not sel or not self.last_result:
            return
        idx = self.fit_list.index(sel[0])
        if idx < len(self.last_result.suggested_fits):
            self.fit_text.config(state=NORMAL)
            self.fit_text.delete("1.0", END)
            self.fit_text.insert(INSERT, self.last_result.suggested_fits[idx].to_text())
            self.fit_text.config(state=DISABLED)

    def copy_dna(self):
        sel = self.fit_list.selection()
        if not sel or not self.last_result:
            messagebox.showinfo("EVE SomRa", "Сначала выберите фит.")
            return
        idx = self.fit_list.index(sel[0])
        dna = self.last_result.suggested_fits[idx].dna_string
        self.clipboard_clear()
        self.clipboard_append(dna)
        self.app.set_status("DNA-строка скопирована в буфер обмена.")

    def export_report(self):
        if not self.last_result:
            messagebox.showinfo("EVE SomRa", "Сначала выполните анализ.")
            return
        path = filedialog.asksaveasfilename(
            title="Сохранить отчёт", defaultextension=".txt",
            filetypes=[("Текст", "*.txt"), ("JSON", "*.json")])
        if not path:
            return
        p = Path(path)
        if p.suffix == ".json":
            p.write_text(json.dumps(self.last_result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            p.write_text(text_report(self.last_result), encoding="utf-8")
        self.app.set_status(f"Отчёт сохранён: {p.name}")


# ─── Вкладка: Генератор фитов ───────────────────────────────────────────────
class FitsTab(_TtkFrameBase):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.current_fit = None
        self._build()

    def _build(self):
        ctrl = Frame(self, bg=PANEL, padx=10, pady=10)
        ctrl.pack(fill=X, padx=8, pady=(8, 4))
        Label(ctrl, text="Корабль:", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.ship_var = StringVar()
        ships = sorted(set(PVP_FITS) | set(PVE_FITS))
        ttk.Combobox(ctrl, textvariable=self.ship_var, width=16, state="readonly",
                     values=ships).pack(side=LEFT, padx=(4, 10))
        self.ship_var.set("Ishtar")
        Label(ctrl, text="Режим:", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.mode_var = StringVar(value="PvP")
        ttk.Combobox(ctrl, textvariable=self.mode_var, width=10, state="readonly",
                     values=["PvP", "PvE"]).pack(side=LEFT, padx=(4, 10))
        Label(ctrl, text="Урон врага:", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.enemy_var = StringVar(value="—")
        ttk.Combobox(ctrl, textvariable=self.enemy_var, width=12, state="readonly",
                     values=["—", "EM", "Thermal", "Kinetic", "Explosive"]).pack(side=LEFT, padx=(4, 10))
        Label(ctrl, text="Оружие:", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.weapon = Entry(ctrl, width=14, bg=PANEL2, fg=TEXT, insertbackground=TEXT)
        self.weapon.pack(side=LEFT, padx=(4, 10))
        Button(ctrl, text="🛠️ Подобрать фит", bg=ACCENT, fg="white", relief="flat",
               padx=12, pady=4, command=self.get_fit).pack(side=LEFT, padx=4)
        Button(ctrl, text="📋 Копировать DNA", bg=PANEL2, fg=TEXT, relief="flat",
               padx=10, pady=4, command=self.copy_dna).pack(side=LEFT, padx=4)

        self.fit_stats = Label(self, text="", bg=PANEL, fg=ACCENT,
                               font=("Segoe UI", 11, "bold"), anchor=W, padx=10, pady=6)
        self.fit_stats.pack(fill=X, padx=8, pady=2)
        self.fit_text = Text(self, bg=PANEL2, fg=TEXT, font=("Consolas", 10), height=16)
        self.fit_text.pack(fill=BOTH, expand=True, padx=8, pady=4)
        self.fit_text.config(state=DISABLED)

        # Сравнение
        cmp_box = Frame(self, bg=PANEL, padx=10, pady=8)
        cmp_box.pack(fill=X, padx=8, pady=(4, 8))
        Label(cmp_box, text="Сравнение (корабли через запятую):", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.cmp_entry = Entry(cmp_box, width=40, bg=PANEL2, fg=TEXT, insertbackground=TEXT)
        self.cmp_entry.insert(0, "Ishtar, Vexor, Drake, Raven")
        self.cmp_entry.pack(side=LEFT, padx=(6, 6))
        Button(cmp_box, text="Сравнить", bg=PANEL2, fg=TEXT, relief="flat",
               padx=10, pady=4, command=self.compare).pack(side=LEFT, padx=4)
        self.cmp_tree = ttk.Treeview(self, columns=("s", "m", "dps", "ehp", "p"),
                                     show="headings", height=5)
        for c, t, w in [("s", "Корабль", 140), ("m", "Режим", 70), ("dps", "DPS", 80),
                        ("ehp", "EHP", 100), ("p", "Цена", 110)]:
            self.cmp_tree.heading(c, text=t)
            self.cmp_tree.column(c, width=w)
        self.cmp_tree.pack(fill=X, padx=8, pady=(0, 8))

    def get_fit(self):
        gen = FitGenerator()
        mode = "pvp" if self.mode_var.get() == "PvP" else "pve"
        fit = gen.get_fit(self.ship_var.get(), mode)
        if not fit:
            messagebox.showerror("EVE SomRa", f"Фит для {self.ship_var.get()} не найден.")
            return
        enemy = self.enemy_var.get()
        if enemy != "—":
            fit = gen.adapt_to_enemy(fit, enemy, self.weapon.get().strip())
        self.current_fit = fit
        self.fit_stats.config(text=f"{fit.ship} — {fit.variant}  ·  DPS {fit.dps:.0f}  ·  EHP {fit.ehp:.0f}  ·  {fmt_isk(fit.price_isk)}")
        self.fit_text.config(state=NORMAL)
        self.fit_text.delete("1.0", END)
        self.fit_text.insert(INSERT, fit.to_text())
        self.fit_text.config(state=DISABLED)
        self.app.set_status(f"Фит: {fit.ship} ({mode.upper()})")

    def copy_dna(self):
        if not self.current_fit:
            messagebox.showinfo("EVE SomRa", "Сначала подберите фит.")
            return
        self.clipboard_clear()
        self.clipboard_append(self.current_fit.dna_string)
        self.app.set_status("DNA-строка скопирована.")

    def compare(self):
        gen = FitGenerator()
        mode = "pvp" if self.mode_var.get() == "PvP" else "pve"
        ships = [s.strip() for s in self.cmp_entry.get().split(",") if s.strip()]
        for row in self.cmp_tree.get_children():
            self.cmp_tree.delete(row)
        for s in ships:
            f = gen.get_fit(s, mode)
            if f:
                self.cmp_tree.insert("", END, values=(f.ship, f.mode.upper(), f"{f.dps:.0f}",
                                                      f"{f.ehp:.0f}", fmt_isk(f.price_isk)))
        self.app.set_status(f"Сравнение: {len(ships)} кораблей")


# ─── Вкладка: База кораблей ──────────────────────────────────────────────────
class DatabaseTab(_TtkFrameBase):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self._build()

    def _build(self):
        ctrl = Frame(self, bg=PANEL, padx=10, pady=10)
        ctrl.pack(fill=X, padx=8, pady=(8, 4))
        Label(ctrl, text="Класс:", bg=PANEL, fg=TEXT).pack(side=LEFT)
        self.cls_var = StringVar(value="Все")
        ttk.Combobox(ctrl, textvariable=self.cls_var, width=16, state="readonly",
                     values=["Все", "frigate", "cruiser", "battlecruiser", "battleship", "capital"]).pack(side=LEFT, padx=(4, 8))
        Button(ctrl, text="Показать", bg=ACCENT, fg="white", relief="flat",
               padx=12, pady=4, command=self.load).pack(side=LEFT, padx=4)
        Label(ctrl, text="Двойной клик по кораблю — открыть его фит.",
              bg=PANEL, fg=MUTED).pack(side=LEFT, padx=12)

        self.tree = ttk.Treeview(self, columns=("n", "c", "r", "role", "pvp", "pve"),
                                 show="headings")
        for c, t, w in [("n", "Корабль", 150), ("c", "Класс", 130), ("r", "Раса", 110),
                        ("role", "Роль", 220), ("pvp", "PvP фит", 80), ("pve", "PvE фит", 80)]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=LEFT, fill=BOTH, expand=True, padx=(8, 0), pady=8)
        vsb.pack(side=RIGHT, fill=Y, pady=8)
        self.tree.bind("<Double-1>", self._open_fit)
        self.load()

    def load(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        cls = self.cls_var.get()
        for s in sorted(SHIPS.values(), key=lambda x: (x.ship_class, x.name)):
            if cls != "Все" and s.ship_class != cls:
                continue
            self.tree.insert("", END, values=(s.name, s.ship_class, s.race, s.role,
                                              "✅" if s.name in PVP_FITS else "—",
                                              "✅" if s.name in PVE_FITS else "—"))
        self.app.set_status(f"База: {len(SHIPS)} кораблей")

    def _open_fit(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        ship = self.tree.item(sel[0])["values"][0]
        fits_tab = self.app.fits_tab
        fits_tab.ship_var.set(ship)
        fits_tab.get_fit()
        self.app.notebook.select(fits_tab)


# ─── Вкладка: Помощь ────────────────────────────────────────────────────────
class HelpTab(_TtkFrameBase):
    def __init__(self, master):
        super().__init__(master)
        txt = Text(self, bg=PANEL2, fg=TEXT, font=("Segoe UI", 11), wrap=WORD)
        txt.pack(fill=BOTH, expand=True, padx=8, pady=8)
        txt.insert(INSERT, f"""{APP_TITLE}  v{APP_VERSION}
{'=' * 60}

⚔️  АНАЛИЗ БОЯ
  • Демо-бой — встроенный пример (Jita Gate Camp, 12 киллмейлов).
  • zKillboard — введите Battle ID с zKillboard.com и нажмите «Анализировать».
  • Файл — откройте JSON/CSV с киллмейлами (формат см. в README.md).
  Результат: ISK efficiency, урон по типам/оружию, потери, топ пилотов,
  рекомендации и предлагаемые фиты. Отчёт экспортируется в .txt/.json.

🛠️  ГЕНЕРАТОР ФИТОВ
  • Выберите корабль и режим (PvP — против игроков, PvE — против NPC).
  • Укажите тип урона и оружие врага — фит адаптируется под него.
  • «Копировать DNA» — строка для импорта фита прямо в игру EVE Online.
  • Сравнение — таблица DPS / EHP / цены нескольких кораблей.

📦  БАЗА КОРАБЛЕЙ
  • 40+ кораблей, 19 готовых фитов. Двойной клик — открыть фит.

ГОРЯЧИЕ КЛАВИШИ
  Ctrl+O — открыть файл боя   Ctrl+E — экспорт отчёта   F5 — демо-бой

Требуется только Python 3.10+ (tkinter входит в стандартную поставку).
""")
        txt.config(state=DISABLED)


# ─── Главное окно ───────────────────────────────────────────────────────────
_TkBase = Tk if Tk is not None else object


class MainWindow(_TkBase):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.configure(bg=BG)
        self.geometry("1150x780")
        self.minsize(900, 620)
        self._center()
        self._style()
        self._menu()
        self._build_main()
        self._statusbar()
        self.bind_all("<Control-o>", lambda e: self.battle_tab.open_file())
        self.bind_all("<Control-e>", lambda e: self.battle_tab.export_report())
        self.bind_all("<F5>", lambda e: self.battle_tab._run_analysis(load_demo_battle()))

    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_width()) // 2
        y = (self.winfo_screenheight() - self.winfo_height()) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("TFrame", background=PANEL)
        st.configure("TNotebook", background=PANEL, borderwidth=0)
        st.configure("TNotebook.Tab", background=PANEL2, foreground=TEXT,
                     padding=(14, 6), font=("Segoe UI", 10))
        st.configure("Treeview", background=PANEL2, fieldbackground=PANEL2,
                     foreground=TEXT, rowheight=24, font=("Segoe UI", 10))
        st.configure("Treeview.Heading", background=PANEL, foreground=MUTED,
                     font=("Segoe UI", 9, "bold"))
        st.configure("TCombobox", fieldbackground=PANEL2, foreground=TEXT)
        st.configure("TButton", background=PANEL2, foreground=TEXT, padding=6)

    def _menu(self):
        m = Menu(self, bg=PANEL, fg=TEXT, activebackground=PANEL2, activeforeground=TEXT)
        self.config(menu=m)
        f = Menu(m, tearoff=0, bg=PANEL, fg=TEXT, activebackground=PANEL2)
        f.add_command(label="Открыть бой…  (Ctrl+O)", command=lambda: self.battle_tab.open_file())
        f.add_command(label="Экспорт отчёта…  (Ctrl+E)", command=lambda: self.battle_tab.export_report())
        f.add_separator()
        f.add_command(label="Выход", command=self.quit)
        m.add_cascade(label="Файл", menu=f)
        b = Menu(m, tearoff=0, bg=PANEL, fg=TEXT, activebackground=PANEL2)
        b.add_command(label="Демо-бой  (F5)", command=lambda: self.battle_tab._run_analysis(load_demo_battle()))
        b.add_command(label="Анализ…", command=lambda: self.notebook.select(self.battle_tab))
        m.add_cascade(label="Бой", menu=b)
        h = Menu(m, tearoff=0, bg=PANEL, fg=TEXT, activebackground=PANEL2)
        h.add_command(label="О программе", command=self._about)
        m.add_cascade(label="Справка", menu=h)

    def _build_main(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=BOTH, expand=True, padx=6, pady=6)
        self.battle_tab = BattleTab(self.notebook, self)
        self.fits_tab = FitsTab(self.notebook, self)
        self.db_tab = DatabaseTab(self.notebook, self)
        self.help_tab = HelpTab(self.notebook)
        self.notebook.add(self.battle_tab, text="⚔️  Анализ боя")
        self.notebook.add(self.fits_tab, text="🛠️  Генератор фитов")
        self.notebook.add(self.db_tab, text="📦  База кораблей")
        self.notebook.add(self.help_tab, text="❓  Помощь")

    def _statusbar(self):
        bar = Frame(self, bg=PANEL, height=26)
        bar.pack(side=BOTTOM, fill=X)
        self.status_var = StringVar(value="Готово.")
        Label(bar, textvariable=self.status_var, bg=PANEL, fg=MUTED,
              font=("Segoe UI", 9), anchor=W).pack(side=LEFT, padx=10)
        Label(bar, text=f"v{APP_VERSION}", bg=PANEL, fg=MUTED,
              font=("Segoe UI", 9)).pack(side=RIGHT, padx=10)

    def set_status(self, text: str):
        self.status_var.set(text)

    def _about(self):
        messagebox.showinfo("О программе",
                            f"{APP_TITLE}\nВерсия {APP_VERSION}\n\n"
                            "Анализ итогов боёв EVE Online и подбор фитов PvP/PvE.\n"
                            "Источники данных: zKillboard API, ESI, JSON/CSV.\n"
                            "Python + Tkinter (стандартная библиотека).")


def run():
    if Tk is None:
        print("Не удалось запустить GUI: модуль tkinter не установлен.")
        print("Windows/macOS: используйте установщик Python с Tcl/Tk.")
        print("Ubuntu/Debian: sudo apt install python3-tk")
        raise SystemExit(1)
    try:
        app = MainWindow()
    except Exception as e:
        print(f"Не удалось запустить GUI: {e}")
        print("Убедитесь, что Python собран с поддержкой tkinter.")
        print("Windows/macOS: tkinter есть в стандартном Python.")
        print("Linux: sudo apt install python3-tk")
        raise SystemExit(1)
    app.mainloop()


if __name__ == "__main__":
    run()
