"""
Orders models: Order, OrderItem, Return, ReturnItem.
"""

import uuid
from django.db import models
from django.core.validators import MinValueValidator
from django.utils.translation import gettext_lazy as _


def generate_order_number():
    return f"IW-{uuid.uuid4().hex[:8].upper()}"


class Order(models.Model):

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        COMPLETED = "completed", _("Completed")
        CANCELLED = "cancelled", _("Cancelled")

    shop = models.ForeignKey(
        "authentication.Shop",
        on_delete=models.CASCADE,
        related_name="orders",
        verbose_name=_("shop"),
    )
    created_by = models.ForeignKey(
        "authentication.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="orders",
        verbose_name=_("created by"),
    )
    order_number = models.CharField(
        _("order number"), max_length=20,
        unique=True, default=generate_order_number, editable=False,
    )
    customer_name = models.CharField(_("customer name"), max_length=200)
    customer_email = models.EmailField(_("customer email"), blank=True)
    customer_phone = models.CharField(_("customer phone"), max_length=20, blank=True)
    status = models.CharField(
        _("status"), max_length=10,
        choices=Status.choices, default=Status.PENDING, db_index=True,
    )
    total_amount = models.DecimalField(
        _("total amount"), max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
    )
    notes = models.TextField(_("notes"), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("order")
        verbose_name_plural = _("orders")
        indexes = [
            models.Index(fields=["shop", "status"]),
            models.Index(fields=["shop", "created_at"]),
            models.Index(fields=["created_by"]),
        ]

    def __str__(self):
        return f"{self.order_number} — {self.customer_name}"

    def recalculate_total(self):
        """Recompute total_amount from order items and save."""
        from django.db.models import Sum
        total = self.items.aggregate(total=Sum("subtotal"))["total"] or 0
        self.total_amount = total
        self.save(update_fields=["total_amount"])


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name=_("order"),
    )
    product = models.ForeignKey(
        "inventory.Product",
        on_delete=models.PROTECT,
        related_name="order_items",
        verbose_name=_("product"),
    )
    quantity = models.PositiveIntegerField(_("quantity"), validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(
        _("unit price"), max_digits=10, decimal_places=2,
        help_text=_("Snapshot of selling price at time of sale."),
    )
    subtotal = models.DecimalField(
        _("subtotal"), max_digits=12, decimal_places=2, default=0,
    )

    class Meta:
        verbose_name = _("order item")
        verbose_name_plural = _("order items")

    def __str__(self):
        return f"{self.quantity} × {self.product.name}"

    def save(self, *args, **kwargs):
        self.subtotal = self.quantity * self.unit_price
        super().save(*args, **kwargs)


class Return(models.Model):

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        APPROVED = "approved", _("Approved")
        REJECTED = "rejected", _("Rejected")
        REFUNDED = "refunded", _("Refunded")

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="returns",
        verbose_name=_("order"),
    )
    reason = models.TextField(_("reason"))
    status = models.CharField(
        _("status"), max_length=10,
        choices=Status.choices, default=Status.PENDING, db_index=True,
    )
    refund_amount = models.DecimalField(
        _("refund amount"), max_digits=10, decimal_places=2,
        null=True, blank=True, validators=[MinValueValidator(0)],
    )
    processed_by = models.ForeignKey(
        "authentication.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="processed_returns",
        verbose_name=_("processed by"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("return")
        verbose_name_plural = _("returns")

    def __str__(self):
        return f"Return #{self.pk} for {self.order.order_number}"


class ReturnItem(models.Model):
    return_request = models.ForeignKey(
        Return,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name=_("return request"),
    )
    order_item = models.ForeignKey(
        OrderItem,
        on_delete=models.PROTECT,
        related_name="return_items",
        verbose_name=_("order item"),
    )
    quantity_returned = models.PositiveIntegerField(
        _("quantity returned"), validators=[MinValueValidator(1)]
    )

    class Meta:
        verbose_name = _("return item")
        verbose_name_plural = _("return items")

    def __str__(self):
        return f"{self.quantity_returned} × {self.order_item.product.name}"
