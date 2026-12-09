#!/usr/bin/env python3
"""
Trip Budget Planner - Desktop GUI (pure Python: Tkinter + Matplotlib)
Run:  python gui.py
"""
import os, sys, json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from trip_budget import TripBudget
from expense import Expense, ExpenseCategory
from currency_converter import CurrencyConverter

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# ---------- Theme ----------
BG = "#0f172a"; PANEL = "#1e293b"; CARD = "#273449"; FG = "#e2e8f0"
MUTED = "#94a3b8"; ACCENT = "#22d3ee"; GOOD = "#34d399"; BAD = "#f87171"; WARN = "#fbbf24"
CAT_COLORS = {"Travel": "#60a5fa", "Stay": "#a78bfa", "Food": "#fbbf24",
              "Activities": "#34d399", "Other": "#f472b6"}
CURRENCIES = ["USD", "EUR", "GBP", "INR", "CAD", "AUD", "JPY", "CNY"]
SYMBOL = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹", "CAD": "C$", "AUD": "A$", "JPY": "¥", "CNY": "¥"}
FONT = "Segoe UI"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Trip Budget Planner")
        self.geometry("1280x860"); self.minsize(1050, 680)
        self.configure(bg=BG)
        self.trip = TripBudget(trip_name="My Weekend Trip", num_people=4, currency="USD")
        self.converter = CurrencyConverter()
        self.selected_index = None
        self._style()
        self._build()
        self.refresh()

    # ---------- styling ----------
    def _style(self):
        s = ttk.Style(self); s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, font=(FONT, 10))
        s.configure("TFrame", background=BG)
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("TLabel", background=PANEL, foreground=FG)
        s.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=(FONT, 9))
        s.configure("H.TLabel", background=PANEL, foreground=FG, font=(FONT, 13, "bold"))
        s.configure("TEntry", fieldbackground=CARD, foreground=FG, insertcolor=FG, bordercolor=CARD, padding=6)
        s.configure("TCombobox", fieldbackground=CARD, background=CARD, foreground=FG, arrowcolor=FG, padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", FG)])
        s.configure("TSpinbox", fieldbackground=CARD, foreground=FG, arrowcolor=FG, padding=5)
        s.configure("Accent.TButton", background=ACCENT, foreground=BG, font=(FONT, 10, "bold"), padding=8, borderwidth=0)
        s.map("Accent.TButton", background=[("active", "#67e8f9")])
        s.configure("Ghost.TButton", background=CARD, foreground=FG, padding=8, borderwidth=0)
        s.map("Ghost.TButton", background=[("active", "#334155")])
        s.configure("Danger.TButton", background="#7f1d1d", foreground=FG, padding=8, borderwidth=0)
        s.map("Danger.TButton", background=[("active", "#991b1b")])
        s.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=32, borderwidth=0)
        s.configure("Treeview.Heading", background=CARD, foreground=MUTED, font=(FONT, 9, "bold"), relief="flat")
        s.map("Treeview", background=[("selected", "#155e75")])
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(16, 8), font=(FONT, 10, "bold"))
        s.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", ACCENT)])
        s.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=CARD, borderwidth=0, thickness=8)
        s.configure("Bad.Horizontal.TProgressbar", background=BAD, troughcolor=CARD, borderwidth=0, thickness=8)

    # ---------- layout ----------
    def _build(self):
        # Header
        head = tk.Frame(self, bg=BG); head.pack(fill="x", padx=20, pady=(16, 8))
        tk.Label(head, text="✈  Trip Budget Planner", bg=BG, fg=FG, font=(FONT, 20, "bold")).pack(side="left")
        for txt, cmd in [("Load Demo", self.load_demo), ("Open", self.open_file), ("Save", self.save_file)]:
            ttk.Button(head, text=txt, style="Ghost.TButton", command=cmd).pack(side="right", padx=4)

        # Trip settings bar
        bar = ttk.Frame(self, style="Panel.TFrame", padding=12); bar.pack(fill="x", padx=20, pady=4)
        self.v_trip = tk.StringVar(value=self.trip.trip_name)
        self.v_people = tk.IntVar(value=self.trip.num_people)
        self.v_cur = tk.StringVar(value=self.trip.currency)
        self.v_budget = tk.StringVar(value="")
        def field(lbl, w):
            f = ttk.Frame(bar, style="Panel.TFrame"); f.pack(side="left", padx=8)
            ttk.Label(f, text=lbl, style="Muted.TLabel").pack(anchor="w"); w(f).pack(anchor="w", pady=(2, 0))
        field("TRIP NAME", lambda p: ttk.Entry(p, textvariable=self.v_trip, width=28))
        field("PEOPLE", lambda p: ttk.Spinbox(p, from_=1, to=50, textvariable=self.v_people, width=6, command=self.apply_trip))
        field("CURRENCY", lambda p: ttk.Combobox(p, values=CURRENCIES, textvariable=self.v_cur, state="readonly", width=8))
        field("TOTAL BUDGET LIMIT (optional)", lambda p: ttk.Entry(p, textvariable=self.v_budget, width=16))
        for v in (self.v_trip, self.v_budget, self.v_cur):
            v.trace_add("write", lambda *_: self.apply_trip())
        self.v_people.trace_add("write", lambda *_: self.apply_trip())

        # Stat cards
        cards = tk.Frame(self, bg=BG); cards.pack(fill="x", padx=20, pady=8)
        self.stat = {}
        for key, title in [("planned", "PLANNED"), ("actual", "ACTUAL SPENT"), ("diff", "DIFFERENCE"),
                           ("pp", "PER PERSON"), ("logged", "LOGGED")]:
            c = tk.Frame(cards, bg=PANEL, padx=16, pady=8); c.pack(side="left", fill="x", expand=True, padx=4)
            tk.Label(c, text=title, bg=PANEL, fg=MUTED, font=(FONT, 9, "bold")).pack(anchor="w")
            val = tk.Label(c, text="—", bg=PANEL, fg=FG, font=(FONT, 18, "bold")); val.pack(anchor="w")
            sub = tk.Label(c, text="", bg=PANEL, fg=MUTED, font=(FONT, 9)); sub.pack(anchor="w")
            self.stat[key] = (val, sub)
        self.progress = ttk.Progressbar(self, maximum=100); self.progress.pack(fill="x", padx=24)
        self.alert = tk.Label(self, text="", bg=BG, fg=WARN, font=(FONT, 10, "bold"), anchor="w")
        self.alert.pack(fill="x", padx=24, pady=(4, 0))

        # Body
        body = tk.Frame(self, bg=BG); body.pack(fill="both", expand=True, padx=20, pady=10)
        self._build_form(body)
        nb = ttk.Notebook(body); nb.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self._build_table(nb); self._build_charts(nb); self._build_converter(nb)

    def _build_form(self, parent):
        f = ttk.Frame(parent, style="Panel.TFrame", padding=16, width=300)
        f.pack(side="left", fill="y"); f.pack_propagate(False)
        self.form_title = ttk.Label(f, text="Add Expense", style="H.TLabel"); self.form_title.pack(anchor="w", pady=(0, 10))
        self.v_name = tk.StringVar(); self.v_cat = tk.StringVar(value="Travel")
        self.v_est = tk.StringVar(); self.v_act = tk.StringVar(); self.v_notes = tk.StringVar()
        for lbl, widget in [
            ("Item name", ttk.Entry(f, textvariable=self.v_name)),
            ("Category", ttk.Combobox(f, values=[c.value for c in ExpenseCategory], textvariable=self.v_cat, state="readonly")),
            ("Estimated amount", ttk.Entry(f, textvariable=self.v_est)),
            ("Actual spent (leave blank if not yet)", ttk.Entry(f, textvariable=self.v_act)),
            ("Notes", ttk.Entry(f, textvariable=self.v_notes)),
        ]:
            ttk.Label(f, text=lbl, style="Muted.TLabel").pack(anchor="w", pady=(4, 2))
            widget.pack(fill="x")
        self.btn_save = ttk.Button(f, text="+  Add Expense", style="Accent.TButton", command=self.save_expense)
        self.btn_save.pack(fill="x", pady=(12, 6))
        row = ttk.Frame(f, style="Panel.TFrame"); row.pack(fill="x")
        ttk.Button(row, text="Clear", style="Ghost.TButton", command=self.clear_form).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.btn_del = ttk.Button(row, text="Delete", style="Danger.TButton", command=self.delete_expense)
        self.btn_del.pack(side="left", fill="x", expand=True, padx=(3, 0))
        self.live = ttk.Label(f, text="", style="Muted.TLabel", wraplength=260); self.live.pack(anchor="w", pady=10)
        for v in (self.v_est, self.v_act): v.trace_add("write", lambda *_: self.live_preview())
        self.bind("<Return>", lambda e: self.save_expense())

    def _build_table(self, nb):
        f = ttk.Frame(nb, style="Panel.TFrame", padding=10); nb.add(f, text="  Expenses  ")
        top = ttk.Frame(f, style="Panel.TFrame"); top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Search", style="Muted.TLabel").pack(side="left")
        self.v_search = tk.StringVar(); self.v_search.trace_add("write", lambda *_: self.refresh_table())
        ttk.Entry(top, textvariable=self.v_search, width=24).pack(side="left", padx=6)
        ttk.Label(top, text="Category", style="Muted.TLabel").pack(side="left", padx=(12, 0))
        self.v_filter = tk.StringVar(value="All")
        cb = ttk.Combobox(top, values=["All"] + [c.value for c in ExpenseCategory], textvariable=self.v_filter, state="readonly", width=12)
        cb.pack(side="left", padx=6); cb.bind("<<ComboboxSelected>>", lambda e: self.refresh_table())
        cols = ("name", "cat", "est", "act", "diff", "status")
        self.tree = ttk.Treeview(f, columns=cols, show="headings", selectmode="browse")
        for c, t, w in zip(cols, ["Item", "Category", "Planned", "Actual", "Difference", "Status"], [220, 100, 100, 100, 110, 130]):
            self.tree.heading(c, text=t, command=lambda c=c: self.sort_by(c)); self.tree.column(c, width=w, anchor="w" if c in ("name", "cat", "status") else "e")
        self.tree.tag_configure("over", foreground=BAD); self.tree.tag_configure("under", foreground=GOOD)
        self.tree.tag_configure("pending", foreground=MUTED)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Delete>", lambda e: self.delete_expense())
        self.sort_key, self.sort_rev = None, False

    def _build_charts(self, nb):
        f = ttk.Frame(nb, style="Panel.TFrame", padding=6); nb.add(f, text="  Charts  ")
        self.fig = Figure(figsize=(8, 5), dpi=100, facecolor=PANEL)
        self.ax1 = self.fig.add_subplot(121); self.ax2 = self.fig.add_subplot(122)
        self.canvas = FigureCanvasTkAgg(self.fig, master=f)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def _build_converter(self, nb):
        f = ttk.Frame(nb, style="Panel.TFrame", padding=30); nb.add(f, text="  Currency Converter  ")
        ttk.Label(f, text="Convert for international trips", style="H.TLabel").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 16))
        self.c_amt = tk.StringVar(value="100"); self.c_from = tk.StringVar(value="EUR"); self.c_to = tk.StringVar(value="USD")
        ttk.Entry(f, textvariable=self.c_amt, width=14, font=(FONT, 14)).grid(row=1, column=0, padx=4)
        ttk.Combobox(f, values=CURRENCIES, textvariable=self.c_from, state="readonly", width=8).grid(row=1, column=1, padx=4)
        ttk.Button(f, text="⇄", style="Ghost.TButton", command=self.swap_cur).grid(row=1, column=2, padx=4)
        ttk.Combobox(f, values=CURRENCIES, textvariable=self.c_to, state="readonly", width=8).grid(row=1, column=3, padx=4)
        self.c_out = tk.Label(f, text="", bg=PANEL, fg=ACCENT, font=(FONT, 28, "bold"))
        self.c_out.grid(row=2, column=0, columnspan=4, sticky="w", pady=24)
        ttk.Button(f, text="Use as estimate in form", style="Accent.TButton", command=self.use_converted).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Label(f, text="Live rates when online; built-in fallback rates when offline.", style="Muted.TLabel").grid(row=4, column=0, columnspan=4, sticky="w", pady=12)
        for v in (self.c_amt, self.c_from, self.c_to): v.trace_add("write", lambda *_: self.do_convert())
        self.after(300, self.do_convert)

    # ---------- helpers ----------
    def money(self, x):
        return f"{SYMBOL.get(self.trip.currency, '')}{x:,.2f}"

    def parse(self, s, allow_blank=False):
        s = s.strip().replace(",", "")
        if not s and allow_blank: return None
        v = float(s)
        if v < 0: raise ValueError("Amounts cannot be negative")
        return v

    def apply_trip(self):
        try:
            name = self.v_trip.get().strip() or "Untitled Trip"
            people = max(1, int(self.v_people.get()))
        except (tk.TclError, ValueError):
            return
        self.trip.trip_name, self.trip.num_people = name, people
        self.trip.currency = self.v_cur.get()
        self.title(f"Trip Budget Planner — {name}")
        self.refresh()

    # ---------- actions ----------
    def save_expense(self):
        try:
            name = self.v_name.get().strip()
            if not name: raise ValueError("Please enter an item name")
            est = self.parse(self.v_est.get()); act = self.parse(self.v_act.get(), allow_blank=True)
            cat = ExpenseCategory(self.v_cat.get())
        except ValueError as e:
            messagebox.showerror("Invalid input", str(e) if "could not convert" not in str(e) else "Amounts must be numbers"); return
        if self.selected_index is not None:
            exp = self.trip._expenses[self.selected_index]
            exp.name, exp.category, exp.estimated_amount, exp.actual_amount, exp.notes = name, cat, est, act, self.v_notes.get()
        else:
            exp = self.trip.create_expense(name, cat, est, act, self.v_notes.get())
        if exp.is_over_budget:
            self.flash(f"⚠  '{exp.name}' is over its estimate by {self.money(exp.difference)}", BAD)
        self.clear_form(); self.refresh()

    def delete_expense(self):
        if self.selected_index is None: return
        exp = self.trip._expenses[self.selected_index]
        if messagebox.askyesno("Delete", f"Delete '{exp.name}'?"):
            del self.trip._expenses[self.selected_index]
            self.clear_form(); self.refresh()

    def clear_form(self):
        self.selected_index = None
        for v in (self.v_name, self.v_est, self.v_act, self.v_notes): v.set("")
        self.v_cat.set("Travel"); self.form_title.config(text="Add Expense")
        self.btn_save.config(text="+  Add Expense")
        if self.tree.selection(): self.tree.selection_remove(self.tree.selection())

    def on_select(self, _):
        sel = self.tree.selection()
        if not sel: return
        self.selected_index = int(sel[0]); exp = self.trip._expenses[self.selected_index]
        self.v_name.set(exp.name); self.v_cat.set(exp.category.value)
        self.v_est.set(f"{exp.estimated_amount:g}")
        self.v_act.set("" if exp.actual_amount is None else f"{exp.actual_amount:g}")
        self.v_notes.set(exp.notes); self.form_title.config(text="Edit Expense / Log Spending")
        self.btn_save.config(text="✓  Update Expense")

    def live_preview(self):
        try:
            est = self.parse(self.v_est.get()); act = self.parse(self.v_act.get(), allow_blank=True)
        except ValueError:
            self.live.config(text=""); return
        txt = f"Per person (planned): {self.money(est / self.trip.num_people)}"
        if act is not None:
            d = act - est
            txt += f"\n{'Over' if d > 0 else 'Under'} estimate by {self.money(abs(d))}"
        self.live.config(text=txt)

    def sort_by(self, col):
        self.sort_rev = not self.sort_rev if self.sort_key == col else False
        self.sort_key = col; self.refresh_table()

    def flash(self, msg, color=WARN):
        self.alert.config(text=msg, fg=color)
        self.after(4000, lambda: self.update_alert())

    def swap_cur(self):
        a, b = self.c_from.get(), self.c_to.get(); self.c_from.set(b); self.c_to.set(a)

    def do_convert(self):
        try:
            amt = float(self.c_amt.get())
            r = self.converter.convert(amt, self.c_from.get(), self.c_to.get())
            self.c_result = r
            self.c_out.config(text=f"{amt:,.2f} {self.c_from.get()} = {r:,.2f} {self.c_to.get()}")
        except Exception:
            self.c_result = None; self.c_out.config(text="Enter a valid amount")

    def use_converted(self):
        if getattr(self, "c_result", None) is None: return
        r = self.converter.convert(float(self.c_amt.get()), self.c_from.get(), self.trip.currency)
        self.v_est.set(f"{r:.2f}"); self.flash(f"Estimate set to {self.money(r)} — fill the item name and add it.", ACCENT)

    # ---------- file ----------
    def save_file(self):
        p = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Trip file", "*.json")],
                                         initialfile=self.trip.trip_name.replace(" ", "_") + ".json")
        if p:
            with open(p, "w") as fh: json.dump(self.trip.to_dict(), fh, indent=2)
            self.flash(f"Saved to {os.path.basename(p)}", GOOD)

    def open_file(self):
        p = filedialog.askopenfilename(filetypes=[("Trip file", "*.json")])
        if not p: return
        try:
            with open(p) as fh: self.trip = TripBudget.from_dict(json.load(fh))
        except Exception as e:
            messagebox.showerror("Open failed", str(e)); return
        self.sync_bar()

    def load_demo(self):
        t = TripBudget(trip_name="Goa Weekend Trip", num_people=4, currency="USD")
        for n, c, e, a in [("Flight Tickets", ExpenseCategory.TRAVEL, 800, 850),
                           ("Beach Resort (2 nights)", ExpenseCategory.ACCOMMODATION, 600, 550),
                           ("Meals & Drinks", ExpenseCategory.FOOD, 300, 280),
                           ("Water Sports & Night Markets", ExpenseCategory.ACTIVITIES, 200, 220),
                           ("Souvenirs & Misc", ExpenseCategory.OTHER, 100, None)]:
            t.create_expense(n, c, e, a)
        self.trip = t; self.sync_bar()

    def sync_bar(self):
        self.v_trip.set(self.trip.trip_name); self.v_people.set(self.trip.num_people)
        self.v_cur.set(self.trip.currency); self.clear_form(); self.refresh()

    # ---------- rendering ----------
    def refresh(self):
        self.refresh_stats(); self.refresh_table(); self.refresh_charts()

    def budget_limit(self):
        try: return self.parse(self.v_budget.get(), allow_blank=True)
        except ValueError: return None

    def refresh_stats(self):
        st = self.trip.get_budget_status(); limit = self.budget_limit()
        planned, actual = st["total_estimated"], st["total_actual"]
        logged_planned = sum(e.estimated_amount for e in self.trip._expenses if e.is_logged)
        diff = actual - logged_planned
        self.stat["planned"][0].config(text=self.money(planned))
        self.stat["planned"][1].config(text=f"{st['total_items']} items" + (f" · limit {self.money(limit)}" if limit else ""))
        self.stat["actual"][0].config(text=self.money(actual), fg=BAD if limit and actual > limit else FG)
        self.stat["actual"][1].config(text=f"{st['over_budget_count']} over · {st['under_budget_count']} under")
        self.stat["diff"][0].config(text=("+" if diff > 0 else "−" if diff < 0 else "") + self.money(abs(diff)),
                                    fg=BAD if diff > 0 else GOOD if diff < 0 else FG)
        self.stat["diff"][1].config(text="overspent on logged items" if diff > 0 else "saved on logged items" if diff < 0 else "on track")
        self.stat["pp"][0].config(text=self.money(self.trip.per_person_share))
        self.stat["pp"][1].config(text=f"planned {self.money(planned / self.trip.num_people)} · {self.trip.num_people} people")
        self.stat["logged"][0].config(text=f"{st['completion_percent']}%")
        self.stat["logged"][1].config(text="of expenses logged")
        ref = limit or planned
        pct = min(100, actual / ref * 100) if ref else 0
        self.progress.config(value=pct, style="Bad.Horizontal.TProgressbar" if ref and actual > ref else "Horizontal.TProgressbar")
        self.update_alert()

    def update_alert(self):
        st = self.trip.get_budget_status(); limit = self.budget_limit()
        over = self.trip.get_over_budget_items()
        if limit and st["total_actual"] > limit:
            self.alert.config(text=f"⚠  OVER TOTAL BUDGET LIMIT by {self.money(st['total_actual'] - limit)}", fg=BAD)
        elif limit and st["total_estimated"] > limit:
            self.alert.config(text=f"⚠  Your plan exceeds the budget limit by {self.money(st['total_estimated'] - limit)}", fg=WARN)
        elif over:
            self.alert.config(text="⚠  Over estimate: " + ", ".join(f"{e.name} (+{self.money(e.difference)})" for e in over), fg=WARN)
        elif self.trip._expenses:
            self.alert.config(text="✓  Everything is within budget", fg=GOOD)
        else:
            self.alert.config(text="Start by adding an expense on the left, or click 'Load Demo'.", fg=MUTED)

    def refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        q = self.v_search.get().lower().strip(); flt = self.v_filter.get()
        rows = [(i, e) for i, e in enumerate(self.trip._expenses)
                if (flt == "All" or e.category.value == flt) and (not q or q in e.name.lower() or q in e.notes.lower())]
        keys = {"name": lambda r: r[1].name.lower(), "cat": lambda r: r[1].category.value,
                "est": lambda r: r[1].estimated_amount, "act": lambda r: r[1].actual_amount or -1,
                "diff": lambda r: r[1].difference, "status": lambda r: (r[1].is_logged, r[1].is_over_budget)}
        if self.sort_key: rows.sort(key=keys[self.sort_key], reverse=self.sort_rev)
        for i, e in rows:
            if not e.is_logged: tag, status = "pending", "○ Not logged"
            elif e.is_over_budget: tag, status = "over", "▲ Over budget"
            else: tag, status = "under", "✓ Within budget"
            d = "—" if not e.is_logged else ("+" if e.difference > 0 else "") + f"{e.difference:,.2f}"
            self.tree.insert("", "end", iid=str(i), tags=(tag,), values=(
                e.name, e.category.value, self.money(e.estimated_amount),
                "—" if not e.is_logged else self.money(e.actual_amount), d, status))
        if self.selected_index is not None and self.tree.exists(str(self.selected_index)):
            self.tree.selection_set(str(self.selected_index))

    def refresh_charts(self):
        for ax in (self.ax1, self.ax2):
            ax.clear(); ax.set_facecolor(PANEL)
            for sp in ax.spines.values(): sp.set_color("#334155")
            ax.tick_params(colors=MUTED)
        exps = self.trip._expenses
        if not exps:
            self.ax1.text(0.5, 0.5, "No expenses yet", color=MUTED, ha="center", transform=self.ax1.transAxes)
            self.ax2.axis("off"); self.canvas.draw_idle(); return
        names = [e.name[:12] + ("…" if len(e.name) > 12 else "") for e in exps]
        x = range(len(exps)); w = 0.38
        self.ax1.bar([i - w / 2 for i in x], [e.estimated_amount for e in exps], w, label="Planned", color="#475569")
        self.ax1.bar([i + w / 2 for i in x], [e.actual_amount or 0 for e in exps], w, label="Actual",
                     color=[BAD if e.is_over_budget else GOOD for e in exps])
        self.ax1.set_xticks(list(x)); self.ax1.set_xticklabels(names, rotation=30, ha="right", fontsize=8)
        self.ax1.set_title("Planned vs Actual", color=FG, fontsize=11)
        self.ax1.legend(facecolor=CARD, edgecolor=CARD, labelcolor=FG, fontsize=8)
        cats = self.trip.get_total_by_category(logged_only=False)
        self.ax2.pie(cats.values(), labels=cats.keys(), autopct="%1.0f%%", startangle=90,
                     colors=[CAT_COLORS.get(k, ACCENT) for k in cats], textprops={"color": FG, "fontsize": 9},
                     wedgeprops={"width": 0.45, "edgecolor": PANEL})
        self.ax2.set_title("Planned by Category", color=FG, fontsize=11)
        self.fig.tight_layout(); self.canvas.draw_idle()


if __name__ == "__main__":
    App().mainloop()
