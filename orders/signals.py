"""
Orders signals — auto stock deduction on order completion, restock on return approval.

Guards against double-firing by tracking the previous status via `update_fields`.
"""

import logging
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Order, Return
from inventory.models import StockAdjustment

logger = logging.getLogger("itemwise.orders")


# ─── Guard: capture previous status before save ───────────────────────────────

@receiver(pre_save, sender=Order)
def capture_previous_order_status(sender, instance, **kwargs):
    """
    Store the DB-persisted status on the instance before saving.
    This prevents the post_save signal from re-running stock logic
    if the order is saved again without a status change.
    """
    if instance.pk:
        try:
            instance._previous_status = Order.objects.values_list(
                "status", flat=True
            ).get(pk=instance.pk)
        except Order.DoesNotExist:
            instance._previous_status = None
    else:
        instance._previous_status = None


@receiver(pre_save, sender=Return)
def capture_previous_return_status(sender, instance, **kwargs):
    """Same guard pattern for Return."""
    if instance.pk:
        try:
            instance._previous_status = Return.objects.values_list(
                "status", flat=True
            ).get(pk=instance.pk)
        except Return.DoesNotExist:
            instance._previous_status = None
    else:
        instance._previous_status = None


# ─── Post-save: act only on genuine status transitions ────────────────────────

@receiver(post_save, sender=Order)
def handle_order_status_change(sender, instance, created, **kwargs):
    if created:
        return
    previous = getattr(instance, "_previous_status", None)
    # Only act when the status has genuinely transitioned TO COMPLETED
    if previous == instance.status:
        return
    if instance.status != Order.Status.COMPLETED:
        return

    for item in instance.items.select_related("product").all():
        product = item.product
        qty_before = product.quantity_in_stock
        new_qty = max(0, qty_before - item.quantity)
        product.quantity_in_stock = new_qty
        product.save(update_fields=["quantity_in_stock"])
        StockAdjustment.objects.create(
            product=product,
            adjustment_type=StockAdjustment.AdjustmentType.SALE,
            quantity_change=-item.quantity,
            quantity_before=qty_before,
            quantity_after=new_qty,
            note=f"Auto-deducted for order {instance.order_number}",
            created_by=instance.created_by,
        )
        logger.info(
            "Stock deducted for order %s: %s — %d units (now %d)",
            instance.order_number, product.name, item.quantity, new_qty,
        )


@receiver(post_save, sender=Return)
def handle_return_approval(sender, instance, created, **kwargs):
    if created:
        return
    previous = getattr(instance, "_previous_status", None)
    # Only restock on the first transition into APPROVED or REFUNDED
    if previous == instance.status:
        return
    if instance.status not in (Return.Status.APPROVED, Return.Status.REFUNDED):
        return

    for return_item in instance.items.select_related("order_item__product").all():
        product = return_item.order_item.product
        qty_before = product.quantity_in_stock
        new_qty = qty_before + return_item.quantity_returned
        product.quantity_in_stock = new_qty
        product.save(update_fields=["quantity_in_stock"])
        StockAdjustment.objects.create(
            product=product,
            adjustment_type=StockAdjustment.AdjustmentType.RETURN,
            quantity_change=return_item.quantity_returned,
            quantity_before=qty_before,
            quantity_after=new_qty,
            note=f"Restocked from return #{instance.pk}",
            created_by=instance.processed_by,
        )
        logger.info(
            "Stock restocked from return #%s: %s +%d (now %d)",
            instance.pk, product.name, return_item.quantity_returned, new_qty,
        )
