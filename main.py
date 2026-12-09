#!/usr/bin/env python3
"""
Trip Budget Planner - Main Entry Point
A Python application to help friends plan weekend trips and track expenses.

Features:
- Plan items (travel, stay, food) with estimates
- Log actual spending
- Calculate per-person share
- Over-budget warnings
- Planned vs Actual comparison chart
- Currency conversion for international trips

Usage:
    python main.py
"""

import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Import the main function from src/main.py
from src.main import main


if __name__ == "__main__":
    main()