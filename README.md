"""
Trip Budget Planner
===================

A Python-based application to help friends plan weekend trips and track expenses.

Features:
- Plan items (travel, stay, food) with estimates
- Log actual spending
- Calculate per-person share
- Over-budget warnings
- Planned vs Actual comparison chart
- Currency conversion for international trips

Author: B.Tech First Year Student
"""

# Trip Budget Planner
A Python project for hackathon to help friends plan and track trip budgets.

## Features
- Plan trip items (travel, stay, food) with estimated costs
- Log actual spending during the trip
- Calculate per-person cost sharing
- Get warnings when overspending
- View planned vs actual spending comparison
- Currency conversion for international trips

## Project Structure
```
Python hackathon/
├── src/
│   ├── __init__.py
│   ├── trip_budget.py          # Main TripBudget class
│   ├── expense.py              # Expense item handling
│   ├── currency_converter.py   # Currency conversion API integration
│   ├── budget_tracker.py       # Budget tracking and warnings
│   └── visualization.py        # Charts and visual comparisons
├── main.py                     # Main entry point
├── requirements.txt            # Python dependencies
└── README.md
```

## Installation
```bash
pip install -r requirements.txt
```

## Usage
```bash
python src/main.py
```
## Desktop Interface (new)

Run the graphical app instead of the terminal version:

```bash
pip install -r requirements.txt
python gui.py
```

Pure Python (Tkinter + Matplotlib). Features: live dashboard cards, add/edit/delete
expenses, log actual spending, per-person share, over-budget alerts, optional total
budget limit, search/filter/sort table, live Planned-vs-Actual and category charts,
currency converter, save/open trips as JSON, and a one-click demo.

## Modern UI (CustomTkinter) - recommended for demo

```bash
pip install -r requirements.txt
python modern_gui.py
```

Unique features: Trip Health Score ring, Budget Forecast, Split & Settle (who owes whom),
What-If simulator, smart tips, dark/light theme, animated numbers, report export.
New logic is in `src/insights.py` (tested in `tests/test_insights.py`).
