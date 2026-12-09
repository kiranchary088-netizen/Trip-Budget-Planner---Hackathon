#!/usr/bin/env python3
"""
Trip Budget Planner - Modern Desktop UI (pure Python, CustomTkinter)
Run:   python modern_gui.py

Your original classes (TripBudget, Expense, CurrencyConverter) do all the real work.
This file is only the interface. The new "smart" logic lives in src/insights.py.

Unique features:
  * Trip Health Score  - animated ring, 0-100
  * Budget Forecast    - predicts the final total from spending so far
  * Split & Settle     - who paid, who owes whom (fewest payments)
  * What-If simulator  - slide "cut Food by 20%" and see savings instantly
  * Smart tips, light/dark theme, count-up animations, report export
"""
import os, sys, json, threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
from trip_budget import TripBudget
from expense import Expense, ExpenseCategory
from currency_converter import CurrencyConverter
import insights

# (matplotlib is imported lazily, only when the Insights page is first opened -> faster start)

# ------------------------------------------------------------------ THEME
# Colours are (light, dark) pairs: CustomTkinter switches automatically.
BG     = ("#f6f6f4", "#141416")      # warm off-white / neutral charcoal (no blue)
SIDE   = ("#ffffff", "#1b1b1f")
CARD   = ("#ffffff", "#212126")
CARD2  = ("#eeeeea", "#2d2d33")
TEXT   = ("#18181b", "#f4f4f5")
MUTED  = ("#6b6b73", "#a1a1aa")
ACCENT = ("#0d9488", "#2dd4bf")
ACCENT_H = ("#0f766e", "#14b8a6")
ON_ACCENT = ("#ffffff", "#0f1a18")   # text colour used on top of ACCENT
GOOD   = ("#059669", "#34d399")
BAD    = ("#dc2626", "#f87171")
WARN   = ("#d97706", "#fbbf24")
CAT_COLORS = {"Travel": "#60a5fa", "Stay": "#a78bfa", "Food": "#fbbf24",
              "Activities": "#34d399", "Other": "#f472b6"}
CURRENCIES = ["INR", "USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CNY"]
SYMBOL = {"USD": "$", "EUR": "€", "GBP": "£", "INR": "₹", "CAD": "C$", "AUD": "A$", "JPY": "¥", "CNY": "¥"}
CATS = [c.value for c in ExpenseCategory]


def col(pair):
    """Pick the light/dark half of a colour pair (needed for raw Canvas / Matplotlib)."""
    return pair[1] if ctk.get_appearance_mode() == "Dark" else pair[0]


def font(size, bold=False):
    return ctk.CTkFont(size=size, weight="bold" if bold else "normal")


_ANIM = [True]   # animations are skipped on the very first draw so the app opens instantly


def tween(widget, start, end, callback, ms=400, steps=15):
    """Smooth animation helper: calls callback(value) with eased values from start to end."""
    token = getattr(widget, "_tween_token", 0) + 1
    widget._tween_token = token          # a newer animation cancels the older one
    if not _ANIM[0] or start == end:
        callback(end)
        return

    def step(i=0):
        if getattr(widget, "_tween_token", 0) != token:
            return
        t = i / steps
        eased = 1 - (1 - t) ** 3         # ease-out
        callback(start + (end - start) * eased)
        if i < steps:
            widget.after(ms // steps, step, i + 1)
    step()


# ---------------------------------------------------------------- WIDGETS
class StatCard(ctk.CTkFrame):
    """A number card whose value counts up smoothly whenever it changes."""
    def __init__(self, master, title, icon):
        super().__init__(master, fg_color=CARD, corner_radius=16)
        self.value = 0.0
        ctk.CTkLabel(self, text=f"{icon}  {title}", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 0))
        self.lbl = ctk.CTkLabel(self, text="—", font=font(26, True), text_color=TEXT)
        self.lbl.pack(anchor="w", padx=18)
        self.sub = ctk.CTkLabel(self, text="", font=font(12), text_color=MUTED)
        self.sub.pack(anchor="w", padx=18, pady=(0, 14))

    def set(self, value, fmt, sub="", color=TEXT):
        self.lbl.configure(text_color=color)
        self.sub.configure(text=sub)
        tween(self.lbl, self.value, value, lambda v: self.lbl.configure(text=fmt(v)), ms=500)
        self.value = value


class HealthRing(ctk.CTkFrame):
    """Animated circular gauge for the Trip Health Score."""
    SIZE = 190

    def __init__(self, master):
        super().__init__(master, fg_color=CARD, corner_radius=16)
        ctk.CTkLabel(self, text="🩺  TRIP HEALTH", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 0))
        self.cv = tk.Canvas(self, width=self.SIZE, height=self.SIZE, highlightthickness=0, bg=col(CARD))
        self.cv.pack(pady=6)
        self.score, self.label = 0, ""

    def draw(self, score):
        cv, s, pad = self.cv, self.SIZE, 16
        cv.configure(bg=col(CARD))
        cv.delete("all")
        cv.create_arc(pad, pad, s - pad, s - pad, start=0, extent=359.9, style="arc", width=14, outline=col(CARD2))
        color = col(GOOD) if score >= 70 else col(WARN) if score >= 50 else col(BAD)
        cv.create_arc(pad, pad, s - pad, s - pad, start=90, extent=-min(3.599 * score, 359.9), style="arc", width=14, outline=color)
        cv.create_text(s / 2, s / 2 - 8, text=str(int(score)), fill=col(TEXT), font=("Segoe UI", 38, "bold"))
        cv.create_text(s / 2, s / 2 + 28, text=self.label, fill=col(MUTED), font=("Segoe UI", 11))

    def set(self, score, label):
        self.label = label
        tween(self, self.score, score, self.draw, ms=500, steps=25)
        self.score = score


class Toast(ctk.CTkLabel):
    """Small pop-up message at the bottom of the window."""
    def __init__(self, master):
        super().__init__(master, text="", corner_radius=12, font=font(13, True), height=38)
        self._job = None

    def show(self, msg, color=ACCENT):
        self.configure(text=f"  {msg}  ", fg_color=color, text_color=ON_ACCENT)
        self.place(relx=0.5, rely=0.96, anchor="s")
        self.lift()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(2600, self.place_forget)


# -------------------------------------------------------------------- APP
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.mode = self.load_pref()
        ctk.set_appearance_mode(self.mode)
        ctk.set_default_color_theme("green")
        self.title("Trip Budget Planner")
        self.geometry("1320x820")
        self.minsize(1120, 700)
        self.configure(fg_color=BG)

        # ---- data (your original classes) ----
        self.members = ["Person 1", "Person 2", "Person 3", "Person 4"]
        self.trip = TripBudget(trip_name="My Weekend Trip", num_people=4, currency="INR")
        self.converter = CurrencyConverter()
        self.selected = None          # index of expense being edited
        self.sort_mode = "Newest"

        # form / setting variables (cheap, so created up-front; pages are built lazily)
        self.v_name = tk.StringVar(value=self.trip.trip_name)
        self.v_cur = tk.StringVar(value=self.trip.currency)
        self.v_limit = tk.StringVar()
        self.v_item = tk.StringVar(); self.v_cat = tk.StringVar(value=CATS[0])
        self.v_est = tk.StringVar(); self.v_act = tk.StringVar()
        self.v_paid = tk.StringVar(value="—"); self.v_notes = tk.StringVar()
        self.v_search = tk.StringVar(); self.v_filter = tk.StringVar(value="All")
        self.v_newmem = tk.StringVar(); self.v_wcat = tk.StringVar(value="Food")
        self.v_amt = tk.StringVar(value="100"); self.v_from = tk.StringVar(value="USD"); self.v_to = tk.StringVar(value="INR")
        self.fx_result = None
        self.built, self.dirty, self.rendered = set(), set(), set()
        self.apply_job = None

        self._build_shell()

    # ------------------------------------------------------------ helpers
    def money(self, x):
        sym = SYMBOL.get(self.trip.currency, self.trip.currency + " ")
        return f"{sym}{x:,.2f}"

    def limit(self):
        try:
            v = float(self.v_limit.get().replace(",", ""))
            return v if v > 0 else None
        except ValueError:
            return None

    def parse(self, text, blank_ok=False):
        text = text.strip().replace(",", "")
        if not text:
            if blank_ok:
                return None
            raise ValueError("Please fill in the amount")
        v = float(text)
        if v < 0:
            raise ValueError("Amount cannot be negative")
        return v

    # -------------------------------------------------------- app shell
    def _build_shell(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        side = ctk.CTkFrame(self, fg_color=SIDE, corner_radius=0, width=230)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        ctk.CTkLabel(side, text="✈  TripWise", font=font(24, True), text_color=ACCENT).pack(anchor="w", padx=24, pady=(28, 2))
        ctk.CTkLabel(side, text="Budget planner for friends", font=font(12), text_color=MUTED).pack(anchor="w", padx=26, pady=(0, 24))

        self.nav = {}
        for key, label in [("dash", "📊   Dashboard"), ("exp", "🧾   Expenses"), ("split", "🤝   Split & Settle"),
                           ("ins", "💡   Insights"), ("fx", "💱   Currency")]:
            b = ctk.CTkButton(side, text=label, anchor="w", height=42, corner_radius=10, font=font(14, True),
                              fg_color="transparent", text_color=TEXT, hover_color=CARD2,
                              command=lambda k=key: self.show(k))
            b.pack(fill="x", padx=14, pady=3)
            self.nav[key] = b

        bottom = ctk.CTkFrame(side, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=14, pady=18)
        for txt, cmd in [("✨ Load Demo", self.load_demo), ("📂 Open Trip", self.open_file), ("💾 Save Trip", self.save_file)]:
            ctk.CTkButton(bottom, text=txt, anchor="w", height=36, corner_radius=10, fg_color=CARD2,
                          text_color=TEXT, hover_color=ACCENT, command=cmd).pack(fill="x", pady=3)
        trow = ctk.CTkFrame(bottom, fg_color=CARD2, corner_radius=12)
        trow.pack(fill="x", pady=(10, 0))
        self.theme_btns = {}
        for m, txt in (("Light", "☀️ Light"), ("Dark", "🌙 Dark")):
            b = ctk.CTkButton(trow, text=txt, height=32, corner_radius=10, font=font(13, True), command=lambda m=m: self.set_theme(m))
            b.pack(side="left", expand=True, fill="x", padx=3, pady=3)
            self.theme_btns[m] = b
        self.style_theme_btns()

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=24, pady=20)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        # pages are built lazily the first time you open them (keeps start-up fast)
        self.builders = {"dash": self._page_dashboard, "exp": self._page_expenses, "split": self._page_split,
                         "ins": self._page_insights, "fx": self._page_currency}
        self.pages = {}
        self.toast = Toast(self)
        self.current = None
        self.show("dash")
        self.bind("<Return>", lambda e: self.save_expense() if self.current == "exp" else None)

    def show(self, key):
        if self.current:
            self.pages[self.current].grid_forget()
        if key not in self.pages:
            self.pages[key] = self.builders[key]()
            self.built.add(key)
            self.dirty.add(key)
        self.pages[key].grid(row=0, column=0, sticky="nsew")
        self.current = key
        for k, b in self.nav.items():
            b.configure(fg_color=ACCENT if k == key else "transparent",
                        text_color=ON_ACCENT if k == key else TEXT)
        self.render(key)

    # ---- lazy rendering: a page is only redrawn when it is visible AND its data changed ----
    def mark(self, *keys):
        self.dirty.update(keys or self.builders.keys())
        if self.current in self.dirty:
            self.render(self.current)

    def render(self, key):
        if key not in self.built or key not in self.dirty:
            return
        self.dirty.discard(key)
        _ANIM[0] = key in self.rendered       # first draw of a page: no animation -> opens instantly
        self.rendered.add(key)
        {"dash": self.refresh_dashboard, "exp": self.refresh_expenses, "split": self.refresh_split,
         "ins": self.refresh_insights, "fx": lambda: None}[key]()
        _ANIM[0] = True

    def refresh(self):
        self.mark()

    # ---- theme (remembered between runs) ----
    PREF_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".tripwise_prefs.json")

    def load_pref(self):
        try:
            with open(self.PREF_FILE, encoding="utf-8") as fh:
                return "Dark" if json.load(fh).get("mode") == "Dark" else "Light"
        except Exception:
            return "Light"

    def style_theme_btns(self):
        for m, b in self.theme_btns.items():
            on = (m == self.mode)
            b.configure(fg_color=ACCENT if on else "transparent", text_color=ON_ACCENT if on else TEXT,
                        hover_color=ACCENT if on else CARD)

    def set_theme(self, mode):
        if mode == self.mode:
            return
        self.mode = mode
        ctk.set_appearance_mode(mode)
        self.style_theme_btns()
        try:
            with open(self.PREF_FILE, "w", encoding="utf-8") as fh:
                json.dump({"mode": mode}, fh)
        except OSError:
            pass
        self.after(30, self.redraw_theme)

    def redraw_theme(self):
        if "dash" in self.built:
            self.ring.draw(self.ring.score)    # canvas colours are not automatic
        self.dirty.add("ins")                  # charts are redrawn when Insights is visible
        if self.current == "ins":
            self.render("ins")

    def title_row(self, parent, title, subtitle):
        ctk.CTkLabel(parent, text=title, font=font(28, True), text_color=TEXT).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(parent, text=subtitle, font=font(13), text_color=MUTED).grid(row=1, column=0, sticky="w", pady=(0, 14))

    # ------------------------------------------------------- DASHBOARD
    def _page_dashboard(self):
        p = ctk.CTkScrollableFrame(self.content, fg_color="transparent")
        p.grid_columnconfigure(0, weight=1)
        self.title_row(p, "Dashboard", "Live overview of your trip budget")

        bar = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        bar.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        ctk.CTkLabel(bar, text="TRIP NAME", font=font(11, True), text_color=MUTED).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 0))
        ctk.CTkLabel(bar, text="CURRENCY", font=font(11, True), text_color=MUTED).grid(row=0, column=1, sticky="w", padx=8, pady=(12, 0))
        ctk.CTkLabel(bar, text="TOTAL BUDGET LIMIT (optional)", font=font(11, True), text_color=MUTED).grid(row=0, column=2, sticky="w", padx=8, pady=(12, 0))
        ctk.CTkLabel(bar, text="TRAVELLERS", font=font(11, True), text_color=MUTED).grid(row=0, column=3, sticky="w", padx=8, pady=(12, 0))
        ctk.CTkEntry(bar, textvariable=self.v_name, width=260, height=36).grid(row=1, column=0, padx=(16, 8), pady=(2, 14))
        ctk.CTkOptionMenu(bar, values=CURRENCIES, variable=self.v_cur, width=100, height=36, fg_color=CARD2,
                          button_color=ACCENT, text_color=TEXT, command=lambda _: self.apply_trip()).grid(row=1, column=1, padx=8, pady=(2, 14))
        ctk.CTkEntry(bar, textvariable=self.v_limit, width=200, height=36, placeholder_text="e.g. 20000").grid(row=1, column=2, padx=8, pady=(2, 14))
        self.lbl_people = ctk.CTkLabel(bar, text="", font=font(14, True), text_color=TEXT)
        self.lbl_people.grid(row=1, column=3, padx=8, pady=(2, 14), sticky="w")
        self.v_name.trace_add("write", lambda *_: self.schedule_apply())
        self.v_limit.trace_add("write", lambda *_: self.schedule_apply())

        row = ctk.CTkFrame(p, fg_color="transparent")
        row.grid(row=3, column=0, sticky="ew", pady=(0, 14))
        self.cards = {}
        for i, (k, t, ic) in enumerate([("plan", "PLANNED", "🎯"), ("act", "SPENT", "💸"),
                                        ("diff", "DIFFERENCE", "⚖️"), ("pp", "PER PERSON", "👤")]):
            row.grid_columnconfigure(i, weight=1, uniform="c")
            c = StatCard(row, t, ic)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 7, 0 if i == 3 else 7))
            self.cards[k] = c

        self.limit_card = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        self.limit_card.grid(row=4, column=0, sticky="ew", pady=(0, 14))
        self.lbl_limit = ctk.CTkLabel(self.limit_card, text="", font=font(13, True), text_color=TEXT)
        self.lbl_limit.pack(anchor="w", padx=18, pady=(12, 4))
        self.bar_limit = ctk.CTkProgressBar(self.limit_card, height=12, progress_color=ACCENT, fg_color=CARD2)
        self.bar_limit.pack(fill="x", padx=18, pady=(0, 14))
        self.bar_limit.set(0)

        mid = ctk.CTkFrame(p, fg_color="transparent")
        mid.grid(row=5, column=0, sticky="ew", pady=(0, 14))
        mid.grid_columnconfigure(1, weight=1)
        left = ctk.CTkFrame(mid, fg_color="transparent")
        left.grid(row=0, column=0, sticky="n", padx=(0, 14))
        self.ring = HealthRing(left)
        self.ring.pack()
        self.fc_card = ctk.CTkFrame(left, fg_color=CARD, corner_radius=16)
        self.fc_card.pack(fill="x", pady=(14, 0))
        ctk.CTkLabel(self.fc_card, text="🔮  FORECAST", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 0))
        self.lbl_fc = ctk.CTkLabel(self.fc_card, text="—", font=font(22, True), text_color=TEXT)
        self.lbl_fc.pack(anchor="w", padx=18)
        self.lbl_fc_sub = ctk.CTkLabel(self.fc_card, text="", font=font(12), text_color=MUTED, wraplength=200, justify="left")
        self.lbl_fc_sub.pack(anchor="w", padx=18, pady=(0, 14))
        self.fc_value = 0.0

        self.cat_card = ctk.CTkFrame(mid, fg_color=CARD, corner_radius=16)
        self.cat_card.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(self.cat_card, text="📂  SPENDING BY CATEGORY (actual vs planned)", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 8))
        self.cat_rows = {}
        for cat in CATS:
            r = ctk.CTkFrame(self.cat_card, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=5)
            ctk.CTkLabel(r, text="●", text_color=CAT_COLORS[cat], font=font(16)).pack(side="left")
            ctk.CTkLabel(r, text=cat, width=90, anchor="w", font=font(13, True), text_color=TEXT).pack(side="left", padx=6)
            pb = ctk.CTkProgressBar(r, height=10, fg_color=CARD2, progress_color=CAT_COLORS[cat])
            pb.pack(side="left", fill="x", expand=True, padx=8)
            pb.set(0)
            lbl = ctk.CTkLabel(r, text="", width=190, anchor="e", font=font(12), text_color=MUTED)
            lbl.pack(side="right")
            self.cat_rows[cat] = (pb, lbl)
        ctk.CTkLabel(self.cat_card, text="", height=8).pack()

        self.tip_card = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        self.tip_card.grid(row=6, column=0, sticky="ew")
        ctk.CTkLabel(self.tip_card, text="💡  SMART INSIGHTS", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 4))
        self.lbl_tips = ctk.CTkLabel(self.tip_card, text="", font=font(14), text_color=TEXT, justify="left", anchor="w", wraplength=820)
        self.lbl_tips.pack(anchor="w", padx=18, pady=(0, 14))
        return p

    def schedule_apply(self):
        """Wait until the user stops typing (350 ms) before redrawing -> no lag per keystroke."""
        if self.apply_job:
            self.after_cancel(self.apply_job)
        self.apply_job = self.after(350, self.apply_trip)

    def apply_trip(self):
        self.apply_job = None
        name = self.v_name.get().strip()
        if name:
            self.trip.trip_name = name
        self.trip.currency = self.v_cur.get()
        self.mark()

    def refresh_dashboard(self):
        t, f = self.trip, insights.forecast(self.trip)
        lim = self.limit()
        diff = t.total_actual - t.total_estimated
        logged = len([e for e in t.expenses if e.is_logged])
        self.lbl_people.configure(text=f"👥 {len(self.members)} people")
        self.cards["plan"].set(t.total_estimated, self.money, f"{len(t.expenses)} items planned")
        self.cards["act"].set(t.total_actual, self.money, f"{logged} logged · {t.get_completion_percentage()}% done")
        self.cards["diff"].set(diff, lambda v: ("+" if v > 0 else "") + self.money(v),
                               "over estimate" if diff > 0 else "under estimate" if diff < 0 else "on target",
                               BAD if diff > 0 else GOOD if diff < 0 else TEXT)
        self.cards["pp"].set(t.per_person_share, self.money, "actual spend ÷ people")

        # budget limit bar
        if lim:
            ratio = t.total_actual / lim
            self.lbl_limit.configure(text=f"Budget limit: {self.money(t.total_actual)} of {self.money(lim)}  ({ratio*100:.0f}%)")
            self.bar_limit.configure(progress_color=BAD if ratio > 1 else WARN if ratio > 0.85 else ACCENT)
            tween(self.bar_limit, self.bar_limit.get(), min(1.0, ratio), self.bar_limit.set)
        else:
            self.lbl_limit.configure(text="Set a total budget limit above to track it here")
            self.bar_limit.set(0)

        score, label = insights.health_score(t)
        self.ring.set(score, label)

        tween(self.lbl_fc, self.fc_value, f["projected"], lambda v: self.lbl_fc.configure(text=self.money(v)))
        self.fc_value = f["projected"]
        if logged:
            self.lbl_fc.configure(text_color=BAD if (lim and f["projected"] > lim) else TEXT)
            self.lbl_fc_sub.configure(text=f"Projected final spend. Plan was {self.money(t.total_estimated)}.")
        else:
            self.lbl_fc_sub.configure(text="Log some actual spending to unlock the forecast.")

        est = t.get_total_by_category(logged_only=False)
        act = t.get_total_by_category(logged_only=True)
        for cat, (pb, lbl) in self.cat_rows.items():
            e, a = est.get(cat, 0), act.get(cat, 0)
            ratio = (a / e) if e else (1.0 if a else 0.0)
            pb.configure(progress_color=CAT_COLORS[cat] if ratio <= 1 else col(BAD))
            tween(pb, pb.get(), min(1.0, ratio), pb.set)
            lbl.configure(text=f"{self.money(a)} / {self.money(e)}")

        self.lbl_tips.configure(text="\n".join("•  " + x for x in insights.tips(t, lim, self.money)))

    # --------------------------------------------------------- EXPENSES
    def _page_expenses(self):
        p = ctk.CTkFrame(self.content, fg_color="transparent")
        p.grid_columnconfigure(1, weight=1)
        p.grid_rowconfigure(2, weight=1)
        self.title_row(p, "Expenses", "Plan items, then log what you actually spent")

        form = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16, width=300)
        form.grid(row=2, column=0, sticky="ns", padx=(0, 16))
        form.grid_propagate(False)
        self.form_title = ctk.CTkLabel(form, text="Add Expense", font=font(17, True), text_color=TEXT)
        self.form_title.pack(anchor="w", padx=18, pady=(16, 6))

        def lab(t):
            ctk.CTkLabel(form, text=t, font=font(11, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(8, 2))
        lab("ITEM NAME");  ctk.CTkEntry(form, textvariable=self.v_item, height=36).pack(fill="x", padx=18)
        lab("CATEGORY");   ctk.CTkOptionMenu(form, values=CATS, variable=self.v_cat, height=36, fg_color=CARD2, button_color=ACCENT, text_color=TEXT).pack(fill="x", padx=18)
        lab("ESTIMATED AMOUNT"); ctk.CTkEntry(form, textvariable=self.v_est, height=36).pack(fill="x", padx=18)
        lab("ACTUAL SPENT (blank = not yet)"); ctk.CTkEntry(form, textvariable=self.v_act, height=36).pack(fill="x", padx=18)
        lab("PAID BY")
        self.paid_menu = ctk.CTkOptionMenu(form, values=["—"] + self.members, variable=self.v_paid, height=36, fg_color=CARD2, button_color=ACCENT, text_color=TEXT)
        self.paid_menu.pack(fill="x", padx=18)
        lab("NOTES"); ctk.CTkEntry(form, textvariable=self.v_notes, height=36).pack(fill="x", padx=18)
        self.btn_save = ctk.CTkButton(form, text="＋  Add Expense", height=40, font=font(14, True), fg_color=ACCENT, hover_color=ACCENT_H,
                                      text_color=ON_ACCENT, command=self.save_expense)
        self.btn_save.pack(fill="x", padx=18, pady=(16, 6))
        r = ctk.CTkFrame(form, fg_color="transparent"); r.pack(fill="x", padx=18)
        ctk.CTkButton(r, text="Clear", height=34, fg_color=CARD2, text_color=TEXT, hover_color=ACCENT, command=self.clear_form).pack(side="left", expand=True, fill="x", padx=(0, 4))
        ctk.CTkButton(r, text="Delete", height=34, fg_color=("#fecaca", "#7f1d1d"), text_color=TEXT, hover_color=BAD, command=self.delete_expense).pack(side="left", expand=True, fill="x", padx=(4, 0))
        self.lbl_live = ctk.CTkLabel(form, text="", font=font(12, True), text_color=MUTED, wraplength=250, justify="left")
        self.lbl_live.pack(anchor="w", padx=18, pady=10)
        self.v_est.trace_add("write", lambda *_: self.live_preview())
        self.v_act.trace_add("write", lambda *_: self.live_preview())

        right = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        right.grid(row=2, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1); right.grid_rowconfigure(1, weight=1)
        tools = ctk.CTkFrame(right, fg_color="transparent")
        tools.grid(row=0, column=0, sticky="ew", padx=14, pady=12)
        ctk.CTkEntry(tools, textvariable=self.v_search, placeholder_text="🔍  Search items…", width=230, height=34).pack(side="left")
        ctk.CTkOptionMenu(tools, values=["All"] + CATS, variable=self.v_filter, width=120, height=34, fg_color=CARD2, button_color=ACCENT, text_color=TEXT,
                          command=lambda _: self.refresh_list()).pack(side="left", padx=8)
        ctk.CTkOptionMenu(tools, values=["Newest", "Name", "Estimated ↓", "Actual ↓", "Over budget first"], width=150, height=34, fg_color=CARD2,
                          button_color=ACCENT, text_color=TEXT, command=self.set_sort).pack(side="left")
        self.v_search.trace_add("write", lambda *_: self.refresh_list())
        self.list_frame = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.list_frame.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))
        self.list_frame.grid_columnconfigure(0, weight=1)
        return p

    def set_sort(self, mode):
        self.sort_mode = mode
        self.refresh_list()

    def live_preview(self):
        try:
            est = self.parse(self.v_est.get()); act = self.parse(self.v_act.get(), True)
        except ValueError:
            self.lbl_live.configure(text="", text_color=MUTED); return
        if act is None:
            self.lbl_live.configure(text="Not logged yet", text_color=MUTED)
        else:
            d = act - est
            self.lbl_live.configure(text=(f"⚠ Over by {self.money(d)}" if d > 0 else f"✓ Saved {self.money(-d)}" if d < 0 else "On target"),
                                    text_color=BAD if d > 0 else GOOD)

    def save_expense(self):
        try:
            name = self.v_item.get().strip()
            if not name:
                raise ValueError("Please enter an item name")
            est = self.parse(self.v_est.get())
            act = self.parse(self.v_act.get(), blank_ok=True)
            cat = ExpenseCategory(self.v_cat.get())
            payer = "" if self.v_paid.get() == "—" else self.v_paid.get()
            if self.selected is not None:                      # EDIT
                e = self.trip._expenses[self.selected]
                e.name, e.category, e.estimated_amount, e.actual_amount = name, cat, est, act
                e.notes, e.paid_by, e.currency = self.v_notes.get(), payer, self.trip.currency
                self.toast.show("Expense updated ✓", GOOD)
            else:                                              # ADD
                x = self.trip.create_expense(name, cat, est, act, self.v_notes.get())
                x.paid_by = payer
                self.toast.show("Expense added ✓", GOOD)
        except ValueError as err:
            self.toast.show(str(err), BAD); return
        self.clear_form(False); self.refresh()

    def delete_expense(self):
        if self.selected is None:
            self.toast.show("Select an expense first", WARN); return
        del self.trip._expenses[self.selected]
        self.toast.show("Expense deleted", WARN)
        self.clear_form(False); self.refresh()

    def clear_form(self, redraw=True):
        self.selected = None
        for v in (self.v_item, self.v_est, self.v_act, self.v_notes):
            v.set("")
        self.v_cat.set(CATS[0]); self.v_paid.set("—")
        if "exp" in self.built:
            self.form_title.configure(text="Add Expense")
            self.btn_save.configure(text="＋  Add Expense")
        if redraw:
            self.mark("exp")

    def select(self, idx):
        e = self.trip._expenses[idx]
        self.selected = idx
        self.v_item.set(e.name); self.v_cat.set(e.category.value)
        self.v_est.set(f"{e.estimated_amount:g}")
        self.v_act.set("" if e.actual_amount is None else f"{e.actual_amount:g}")
        self.v_paid.set(e.paid_by or "—"); self.v_notes.set(e.notes)
        self.form_title.configure(text="Edit Expense")
        self.btn_save.configure(text="💾  Save Changes")
        self.mark("exp")

    def refresh_expenses(self):
        self.paid_menu.configure(values=["—"] + self.members)
        self.refresh_list()

    def refresh_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        items = list(enumerate(self.trip._expenses))
        q, cat = self.v_search.get().lower().strip(), self.v_filter.get()
        items = [(i, e) for i, e in items if (not q or q in e.name.lower() or q in e.notes.lower()) and (cat == "All" or e.category.value == cat)]
        m = self.sort_mode
        if m == "Name": items.sort(key=lambda x: x[1].name.lower())
        elif m == "Estimated ↓": items.sort(key=lambda x: -x[1].estimated_amount)
        elif m == "Actual ↓": items.sort(key=lambda x: -(x[1].actual_amount or 0))
        elif m == "Over budget first": items.sort(key=lambda x: -x[1].difference)
        else: items.reverse()
        if not items:
            ctk.CTkLabel(self.list_frame, text="No expenses yet.\nAdd one on the left, or press ✨ Load Demo.",
                         font=font(14), text_color=MUTED).grid(pady=60)
            return
        for r, (i, e) in enumerate(items):
            sel = (i == self.selected)
            row = ctk.CTkFrame(self.list_frame, corner_radius=12, fg_color=ACCENT if sel else CARD2)
            row.grid(row=r, column=0, sticky="ew", pady=3, padx=2)
            row.grid_columnconfigure(1, weight=1)
            tc = ON_ACCENT if sel else TEXT
            mc = ("#ccfbf1", "#134e4a") if sel else MUTED
            ctk.CTkLabel(row, text="●", font=font(20), text_color=CAT_COLORS[e.category.value], width=34).grid(row=0, column=0, rowspan=2, padx=(10, 0))
            ctk.CTkLabel(row, text=e.name, font=font(14, True), text_color=tc, anchor="w").grid(row=0, column=1, sticky="w", pady=(8, 0))
            sub = e.category.value + (f" · paid by {e.paid_by}" if e.paid_by else "") + (f" · {e.notes}" if e.notes else "")
            ctk.CTkLabel(row, text=sub, font=font(11), text_color=mc, anchor="w").grid(row=1, column=1, sticky="w", pady=(0, 8))
            ctk.CTkLabel(row, text=f"Est {self.money(e.estimated_amount)}", font=font(12), text_color=mc).grid(row=0, column=2, padx=12, sticky="e", pady=(8, 0))
            if e.is_logged:
                txt = f"{self.money(e.actual_amount)}  ({'+' if e.difference > 0 else ''}{self.money(e.difference)})"
                clr = tc if sel else (BAD if e.is_over_budget else GOOD)
            else:
                txt, clr = "not logged", mc
            ctk.CTkLabel(row, text=txt, font=font(13, True), text_color=clr).grid(row=1, column=2, padx=12, sticky="e", pady=(0, 8))
            for w in [row] + list(row.winfo_children()):
                w.bind("<Button-1>", lambda ev, idx=i: self.select(idx))

    # ----------------------------------------------------- SPLIT & SETTLE
    def _page_split(self):
        p = ctk.CTkScrollableFrame(self.content, fg_color="transparent")
        p.grid_columnconfigure(0, weight=1)
        self.title_row(p, "Split & Settle", "Who paid what, and the fewest payments to make everyone even")
        mem = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        mem.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        ctk.CTkLabel(mem, text="👥  TRAVELLERS", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 6))
        self.mem_box = ctk.CTkFrame(mem, fg_color="transparent")
        self.mem_box.pack(fill="x", padx=14)
        add = ctk.CTkFrame(mem, fg_color="transparent"); add.pack(fill="x", padx=18, pady=14)
        e = ctk.CTkEntry(add, textvariable=self.v_newmem, placeholder_text="Add a friend's name", width=240, height=36)
        e.pack(side="left")
        e.bind("<Return>", lambda ev: self.add_member())
        ctk.CTkButton(add, text="Add", width=80, height=36, fg_color=ACCENT, hover_color=ACCENT_H, text_color=ON_ACCENT, command=self.add_member).pack(side="left", padx=8)

        self.bal_card = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        self.bal_card.grid(row=3, column=0, sticky="ew", pady=(0, 14))
        self.set_card = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        self.set_card.grid(row=4, column=0, sticky="ew")
        return p

    def add_member(self):
        n = self.v_newmem.get().strip()
        if not n or n in self.members:
            self.toast.show("Enter a new, unique name", WARN); return
        self.members.append(n); self.v_newmem.set("")
        self.sync_members()

    def remove_member(self, name):
        if len(self.members) <= 1:
            self.toast.show("At least one traveller is required", WARN); return
        self.members.remove(name)
        for e in self.trip._expenses:
            if e.paid_by == name:
                e.paid_by = ""
        self.sync_members()

    def sync_members(self):
        self.trip.num_people = len(self.members)
        self.refresh()

    def refresh_split(self):
        for w in self.mem_box.winfo_children():
            w.destroy()
        for m in self.members:
            chip = ctk.CTkFrame(self.mem_box, fg_color=CARD2, corner_radius=20)
            chip.pack(side="left", padx=4, pady=3)
            ctk.CTkLabel(chip, text="🙂 " + m, font=font(13, True), text_color=TEXT).pack(side="left", padx=(12, 4), pady=6)
            ctk.CTkButton(chip, text="✕", width=26, height=26, corner_radius=13, fg_color="transparent", text_color=MUTED,
                          hover_color=BAD, command=lambda n=m: self.remove_member(n)).pack(side="left", padx=(0, 6))
        rows, transfers, unassigned = insights.settle_up(self.trip, self.members)
        for w in self.bal_card.winfo_children() + self.set_card.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.bal_card, text="⚖️  BALANCES", font=font(12, True), text_color=MUTED).grid(row=0, column=0, sticky="w", padx=18, pady=(14, 6))
        for c, h in enumerate(["Name", "Paid", "Fair share", "Balance"]):
            ctk.CTkLabel(self.bal_card, text=h, font=font(11, True), text_color=MUTED, width=150, anchor="w").grid(row=1, column=c, padx=(18 if c == 0 else 4, 4), sticky="w")
        for r, (name, paid, share, net) in enumerate(rows, start=2):
            ctk.CTkLabel(self.bal_card, text=name, font=font(14, True), text_color=TEXT, anchor="w", width=150).grid(row=r, column=0, padx=(18, 4), pady=3, sticky="w")
            ctk.CTkLabel(self.bal_card, text=self.money(paid), text_color=TEXT, anchor="w", width=150).grid(row=r, column=1, padx=4, sticky="w")
            ctk.CTkLabel(self.bal_card, text=self.money(share), text_color=TEXT, anchor="w", width=150).grid(row=r, column=2, padx=4, sticky="w")
            ctk.CTkLabel(self.bal_card, text=("gets back " if net > 0.005 else "owes " if net < -0.005 else "settled ") + (self.money(abs(net)) if abs(net) > 0.005 else ""),
                         font=font(13, True), text_color=GOOD if net > 0.005 else BAD if net < -0.005 else MUTED, anchor="w", width=190).grid(row=r, column=3, padx=4, sticky="w")
        ctk.CTkLabel(self.bal_card, text="", height=8).grid(row=len(rows) + 2, column=0)

        ctk.CTkLabel(self.set_card, text="🤝  SETTLE UP (fewest payments)", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 6))
        if transfers:
            for a, b, amt in transfers:
                ctk.CTkLabel(self.set_card, text=f"{a}   →   {b}      {self.money(amt)}", font=font(16, True), text_color=TEXT).pack(anchor="w", padx=22, pady=3)
        else:
            ctk.CTkLabel(self.set_card, text="Nothing to settle yet. Log actual spending and choose 'Paid by' on each expense.",
                         font=font(13), text_color=MUTED, wraplength=760, justify="left").pack(anchor="w", padx=22, pady=3)
        if unassigned > 0:
            ctk.CTkLabel(self.set_card, text=f"Note: {self.money(unassigned)} has no 'Paid by' and is left out of the split.", font=font(12), text_color=WARN).pack(anchor="w", padx=22, pady=(6, 0))
        ctk.CTkLabel(self.set_card, text="", height=8).pack()

    # ---------------------------------------------------------- INSIGHTS
    def _page_insights(self):
        p = ctk.CTkScrollableFrame(self.content, fg_color="transparent")
        p.grid_columnconfigure(0, weight=1)
        self.title_row(p, "Insights", "Charts, what-if simulator and report export")
        ch = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        ch.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        import matplotlib
        matplotlib.use("TkAgg")
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        self.fig = Figure(figsize=(9, 3.9), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=ch)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=10)

        wi = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        wi.grid(row=3, column=0, sticky="ew", pady=(0, 14))
        ctk.CTkLabel(wi, text="🧪  WHAT-IF SIMULATOR", font=font(12, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(14, 4))
        r = ctk.CTkFrame(wi, fg_color="transparent"); r.pack(fill="x", padx=18)
        ctk.CTkLabel(r, text="What if we cut", text_color=TEXT, font=font(14)).pack(side="left")
        ctk.CTkOptionMenu(r, values=CATS, variable=self.v_wcat, width=120, fg_color=CARD2, button_color=ACCENT, text_color=TEXT,
                          command=lambda _: self.update_whatif()).pack(side="left", padx=8)
        ctk.CTkLabel(r, text="by", text_color=TEXT, font=font(14)).pack(side="left")
        self.sl = ctk.CTkSlider(r, from_=0, to=60, number_of_steps=60, width=260, progress_color=ACCENT, button_color=ACCENT, command=lambda _: self.update_whatif())
        self.sl.set(20); self.sl.pack(side="left", padx=10)
        self.lbl_pct = ctk.CTkLabel(r, text="20%", font=font(14, True), text_color=ACCENT)
        self.lbl_pct.pack(side="left")
        self.lbl_wi = ctk.CTkLabel(wi, text="", font=font(15, True), text_color=TEXT, justify="left", wraplength=800)
        self.lbl_wi.pack(anchor="w", padx=18, pady=(10, 16))

        ctk.CTkButton(p, text="📄  Export Trip Report (.txt)", height=42, font=font(14, True), fg_color=ACCENT, hover_color=ACCENT_H,
                      text_color=ON_ACCENT, command=self.export_report).grid(row=4, column=0, sticky="w")
        return p

    def refresh_insights(self):
        self.update_whatif()
        self.draw_charts()

    def update_whatif(self):
        pct = self.sl.get()
        self.lbl_pct.configure(text=f"{pct:.0f}%")
        w = insights.what_if(self.trip, self.v_wcat.get(), pct)
        self.lbl_wi.configure(text=f"You would save {self.money(w['saving'])}.   New planned total: {self.money(w['new_total'])}   "
                                   f"({self.money(w['new_per_person'])} per person)")

    def draw_charts(self):
        face, fg, mut = col(CARD), col(TEXT), col(MUTED)
        self.fig.clear(); self.fig.set_facecolor(face)
        est = self.trip.get_total_by_category(False); act = self.trip.get_total_by_category(True)
        if not est:
            ax = self.fig.add_subplot(111); ax.set_facecolor(face); ax.axis("off")
            ax.text(0.5, 0.5, "Add expenses to see charts", ha="center", va="center", color=mut, fontsize=14)
        else:
            cats = [c for c in CATS if c in est]
            ax1 = self.fig.add_subplot(121); ax2 = self.fig.add_subplot(122)
            ax1.set_facecolor(face)
            x = range(len(cats)); wd = 0.38
            ax1.bar([i - wd / 2 for i in x], [est[c] for c in cats], wd, label="Planned", color="#9ca3af")
            ax1.bar([i + wd / 2 for i in x], [act.get(c, 0) for c in cats], wd, label="Actual", color="#14b8a6")
            ax1.set_xticks(list(x)); ax1.set_xticklabels(cats, color=fg, fontsize=9)
            ax1.tick_params(colors=mut)
            for s in ("top", "right"): ax1.spines[s].set_visible(False)
            for s in ("left", "bottom"): ax1.spines[s].set_color(mut)
            ax1.set_title("Planned vs Actual", color=fg, fontsize=12, fontweight="bold")
            ax1.legend(facecolor=face, labelcolor=fg, frameon=False)
            data, title = (act, "Where the money went") if act else (est, "Planned split")
            keys = [c for c in CATS if data.get(c)]
            ax2.pie([data[k] for k in keys], labels=keys, colors=[CAT_COLORS[k] for k in keys], autopct="%1.0f%%",
                    startangle=90, pctdistance=0.78, textprops={"color": fg, "fontsize": 9},
                    wedgeprops=dict(width=0.38, edgecolor=face))
            ax2.set_title(title, color=fg, fontsize=12, fontweight="bold")
        self.fig.tight_layout()
        self.canvas.draw()

    def export_report(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=f"{self.trip.trip_name}_report.txt", filetypes=[("Text", "*.txt")])
        if not path:
            return
        t = self.trip
        score, label = insights.health_score(t)
        f = insights.forecast(t)
        rows, transfers, _ = insights.settle_up(t, self.members)
        L = [f"TRIP REPORT: {t.trip_name}", "=" * 50,
             f"People: {len(self.members)} ({', '.join(self.members)})", f"Currency: {t.currency}", "",
             f"Planned total : {self.money(t.total_estimated)}", f"Actual spent  : {self.money(t.total_actual)}",
             f"Per person    : {self.money(t.per_person_share)}", f"Forecast final: {self.money(f['projected'])}",
             f"Health score  : {score}/100 ({label})", "", "EXPENSES", "-" * 50]
        for e in t.expenses:
            a = self.money(e.actual_amount) if e.is_logged else "not logged"
            L.append(f"{e.name:<24}{e.category.value:<12} est {self.money(e.estimated_amount):>12}  act {a:>12}  {e.paid_by}")
        L += ["", "SETTLE UP", "-" * 50] + ([f"{a} pays {b}: {self.money(m)}" for a, b, m in transfers] or ["Nothing to settle"])
        L += ["", "SMART INSIGHTS", "-" * 50] + insights.tips(t, self.limit(), self.money)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(L))
        self.toast.show("Report exported ✓", GOOD)

    # ---------------------------------------------------------- CURRENCY
    def _page_currency(self):
        p = ctk.CTkFrame(self.content, fg_color="transparent")
        p.grid_columnconfigure(0, weight=1)
        self.title_row(p, "Currency Converter", "Live exchange rates (offline fallback built in)")
        card = ctk.CTkFrame(p, fg_color=CARD, corner_radius=16)
        card.grid(row=2, column=0, sticky="nw")
        r = ctk.CTkFrame(card, fg_color="transparent"); r.pack(padx=22, pady=22)
        ctk.CTkEntry(r, textvariable=self.v_amt, width=140, height=40, font=font(16)).pack(side="left")
        ctk.CTkOptionMenu(r, values=CURRENCIES, variable=self.v_from, width=100, height=40, fg_color=CARD2, button_color=ACCENT, text_color=TEXT).pack(side="left", padx=8)
        ctk.CTkButton(r, text="⇄", width=40, height=40, fg_color=CARD2, text_color=TEXT, hover_color=ACCENT, command=self.swap_cur).pack(side="left")
        ctk.CTkOptionMenu(r, values=CURRENCIES, variable=self.v_to, width=100, height=40, fg_color=CARD2, button_color=ACCENT, text_color=TEXT).pack(side="left", padx=8)
        ctk.CTkButton(r, text="Convert", height=40, fg_color=ACCENT, hover_color=ACCENT_H, text_color=ON_ACCENT, font=font(14, True), command=self.do_convert).pack(side="left", padx=8)
        self.lbl_fx = ctk.CTkLabel(card, text="", font=font(30, True), text_color=TEXT)
        self.lbl_fx.pack(padx=22, pady=(0, 6), anchor="w")
        self.btn_use = ctk.CTkButton(card, text="Use as estimate in Expenses →", height=36, fg_color=CARD2, text_color=TEXT, hover_color=ACCENT, command=self.use_converted)
        self.btn_use.pack(padx=22, pady=(0, 22), anchor="w")
        self.fx_result = None
        return p

    def swap_cur(self):
        a, b = self.v_from.get(), self.v_to.get()
        self.v_from.set(b); self.v_to.set(a)

    def do_convert(self):
        try:
            amt = self.parse(self.v_amt.get())
        except ValueError as err:
            self.toast.show(str(err), BAD); return
        self.lbl_fx.configure(text="Fetching rates…", text_color=MUTED)
        f, t = self.v_from.get(), self.v_to.get()

        def work():                                     # network call off the UI thread
            self.converter._rates_cache = None
            self.converter.set_base_currency("USD")
            res = self.converter.convert(amt, f, t)
            self.after(0, lambda: self.show_fx(amt, f, res, t))
        threading.Thread(target=work, daemon=True).start()

    def show_fx(self, amt, f, res, t):
        self.fx_result = res
        self.lbl_fx.configure(text=f"{amt:,.2f} {f}  =  {res:,.2f} {t}", text_color=TEXT)

    def use_converted(self):
        if self.fx_result is None:
            self.toast.show("Convert something first", WARN); return
        self.v_est.set(f"{self.fx_result:g}")
        self.show("exp")

    # ------------------------------------------------------- SAVE / LOAD
    def save_file(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile=f"{self.trip.trip_name}.json", filetypes=[("Trip file", "*.json")])
        if not path:
            return
        data = self.trip.to_dict()
        data["members"] = self.members
        data["limit"] = self.v_limit.get()
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
        self.toast.show("Trip saved ✓", GOOD)

    def open_file(self):
        path = filedialog.askopenfilename(filetypes=[("Trip file", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            self.load_data(data)
            self.toast.show("Trip loaded ✓", GOOD)
        except Exception as err:
            messagebox.showerror("Could not open file", str(err))

    def load_data(self, data):
        self.trip = TripBudget.from_dict(data)
        self.members = data.get("members") or [f"Person {i + 1}" for i in range(self.trip.num_people)]
        self.trip.num_people = len(self.members)
        self.v_name.set(self.trip.trip_name); self.v_cur.set(self.trip.currency)
        self.v_limit.set(data.get("limit", ""))
        self.clear_form(False); self.refresh()

    def load_demo(self):
        names = ["Aarav", "Sai", "Meera", "Rohan"]
        d = {"trip_name": "Goa Weekend", "num_people": 4, "currency": "INR", "members": names, "limit": "20000", "expenses": [
            {"name": "Train tickets", "category": "Travel", "estimated_amount": 4000, "actual_amount": 4200, "paid_by": "Aarav"},
            {"name": "Beach hostel (2 nights)", "category": "Stay", "estimated_amount": 6000, "actual_amount": 5600, "paid_by": "Sai"},
            {"name": "Seafood dinner", "category": "Food", "estimated_amount": 2000, "actual_amount": 2900, "paid_by": "Meera", "notes": "birthday treat"},
            {"name": "Breakfasts", "category": "Food", "estimated_amount": 1200, "actual_amount": 1100, "paid_by": "Sai"},
            {"name": "Scooter rental", "category": "Travel", "estimated_amount": 1600, "actual_amount": 1600, "paid_by": "Rohan"},
            {"name": "Water sports", "category": "Activities", "estimated_amount": 3000},
            {"name": "Souvenirs", "category": "Other", "estimated_amount": 1000}]}
        self.load_data(d)
        self.toast.show("Demo trip loaded ✨", ACCENT)

    # ----------------------------------------------------------- REFRESH


if __name__ == "__main__":
    App().mainloop()
