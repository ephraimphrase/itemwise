"""
Inventory Django signals.

Automatically creates a SALE StockAdjustment when an order is completed,
and a RETURN StockAdjustment when a return is refunded.
(Signals are connected in orders/signals.py — this file handles inventory-side logic.)
"""

# Signals connecting inventory logic are defined in orders/signals.py
# to avoid circular imports. This file is intentionally minimal.
