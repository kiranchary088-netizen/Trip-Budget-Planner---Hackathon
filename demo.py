#!/usr/bin/env python3
"""
Demo script for Trip Budget Planner
Demonstrates all features of the application.
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from trip_budget import TripBudget
from expense import Expense, ExpenseCategory
from visualization import BudgetVisualizer
from currency_converter import CurrencyConverter


def demo_trip_planner():
    """Run a demonstration of the Trip Budget Planner."""
    print("="*70)
    print("🚀 Trip Budget Planner - DEMO")
    print("="*70)
    
    # Create a new trip
    print("\n1️⃣ Creating a weekend trip to Goa...")
    trip = TripBudget(trip_name="Goa Weekend Trip", num_people=4, currency="USD")
    print(f"   ✅ Trip '{trip.trip_name}' created for {trip.num_people} people")
    
    # Add expenses
    print("\n2️⃣ Adding planned expenses...")
    
    # Travel expense
    flight = trip.create_expense(
        name="Flight Tickets",
        category=ExpenseCategory.TRAVEL,
        estimated_amount=800.00
    )
    print(f"   ✅ Added: {flight.name} - ${flight.estimated_amount:.2f}")
    
    # Accommodation
    hotel = trip.create_expense(
        name="Beach Resort (2 nights)",
        category=ExpenseCategory.ACCOMMODATION,
        estimated_amount=600.00
    )
    print(f"   ✅ Added: {hotel.name} - ${hotel.estimated_amount:.2f}")
    
    # Food
    food = trip.create_expense(
        name="Meals & Drinks",
        category=ExpenseCategory.FOOD,
        estimated_amount=300.00
    )
    print(f"   ✅ Added: {food.name} - ${food.estimated_amount:.2f}")
    
    # Activities
    activities = trip.create_expense(
        name="Water Sports & Night Markets",
        category=ExpenseCategory.ACTIVITIES,
        estimated_amount=200.00
    )
    print(f"   ✅ Added: {activities.name} - ${activities.estimated_amount:.2f}")
    
    other = trip.create_expense(
        name="Souvenirs & Misc",
        category=ExpenseCategory.OTHER,
        estimated_amount=100.00
    )
    print(f"   ✅ Added: {other.name} - ${other.estimated_amount:.2f}")
    
    # View planned totals
    print("\n3️⃣ Planned Budget Summary:")
    status = trip.get_budget_status()
    print(f"   Total Planned: ${status['total_estimated']:.2f}")
    for cat, amount in status.items():
        if cat in ['total_estimated', 'total_actual', 'difference']:
            continue
    for exp in trip.expenses:
        print(f"   • {exp.name}: ${exp.estimated_amount:.2f} [{exp.category.value}]")
    
    # Log actual spending
    print("\n4️⃣ Logging actual spending...")
    
    # Simulate logging actual amounts
    flight.set_actual_amount(850.00)  # Over budget
    hotel.set_actual_amount(550.00)   # Under budget
    food.set_actual_amount(280.00)    # Under budget
    activities.set_actual_amount(220.00)  # Over budget
    other.set_actual_amount(150.00)   # Over budget
    
    print(f"   ✅ Flight: ${flight.actual_amount:.2f} (overspent by ${flight.difference:.2f})")
    print(f"   ✅ Hotel: ${hotel.actual_amount:.2f} (saved ${hotel.difference * -1:.2f})")
    print(f"   ✅ Food: ${food.actual_amount:.2f}")
    print(f"   ✅ Activities: ${activities.actual_amount:.2f} (overspent by ${activities.difference:.2f})")
    print(f"   ✅ Other: ${other.actual_amount:.2f} (overspent by ${other.difference:.2f})")
    
    # Budget status
    print("\n5️⃣ Final Budget Status:")
    status = trip.get_budget_status()
    print(f"   Total Planned: ${status['total_estimated']:.2f}")
    print(f"   Total Actual:   ${status['total_actual']:.2f}")
    print(f"   Difference:     ${status['difference']:.2f}")
    
    if status['is_overall_over_budget']:
        print(f"   ⚠️  OVER BUDGET by ${abs(status['difference']):.2f}")
    else:
        print(f"   ✅ Under budget!")
    
    print(f"\n   Per Person Share: ${trip.per_person_share:.2f}")
    print(f"   Expenses Logged: {len([e for e in trip.expenses if e.is_logged])}/{len(trip.expenses)}")
    
    # Over budget items
    print("\n6️⃣ Over Budget Items:")
    over = trip.get_over_budget_items()
    if over:
        for exp in over:
            print(f"   ⚠️  {exp.name}: Overspent by ${exp.difference:.2f}")
    else:
        print("   ✅ All items within budget!")
    
    # Currency conversion
    print("\n7️⃣ Currency Conversion Demo (EUR to USD):")
    converter = CurrencyConverter()
    converted = converter.convert(500, "EUR", "USD")
    print(f"   500 EUR = {converted:.2f} USD")
    
    converted2 = converter.convert(1000, "INR", "USD")
    print(f"   1000 INR = {converted2:.2f} USD")
    
    converted3 = converter.convert(100, "GBP", "USD")
    print(f"   100 GBP = {converted3:.2f} USD")
    
    # Generate visualization
    print("\n8️⃣ Generating comparison chart...")
    os.makedirs("data", exist_ok=True)
    visualizer = BudgetVisualizer()
    chart_path = visualizer.create_planned_vs_actual_chart(
        trip.expenses, 
        trip.trip_name, 
        "data/budget_comparison.png"
    )
    if chart_path:
        print(f"   ✅ Chart saved to: {chart_path}")
    
    # Final summary
    print("\n" + "="*70)
    print("📊 FINAL SUMMARY")
    print("="*70)
    print(f"\n📍 Trip: {trip.trip_name}")
    print(f"👥 People: {trip.num_people}")
    print(f"💰 Total Estimated: ${status['total_estimated']:.2f}")
    print(f"💸 Total Actual: ${status['total_actual']:.2f}")
    print(f"👥 Per Person: ${trip.per_person_share:.2f}")
    
    if status['is_overall_over_budget']:
        print(f"⚠️  OVER BUDGET by ${abs(status['difference']):.2f}")
    else:
        print(f"✅ SAVED ${abs(status['difference']):.2f} under budget")
    
    print("\n" + "="*70)
    print("✅ Demo completed successfully!")
    print("="*70)


if __name__ == "__main__":
    demo_trip_planner()