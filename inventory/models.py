"""
Inventory models: Category, Supplier, Product, StockAdjustment.
All scoped to a Shop (tenant).
"""

from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.validators import MinValueValidator


class Category(models.Model):
    shop = models.ForeignKey(
        "authentication.Shop",
        on_delete=models.CASCADE,
        related_name="categories",
        verbose_name=_("shop"),
    )
    name = models.CharField(_("name"), max_length=100)
    description = models.TextField(_("description"), blank=True)
    image = models.ImageField(_("image"), upload_to="categories/", blank=True, null=True)
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("category")
        verbose_name_plural = _("categories")
        unique_together = [["shop", "name"]]
        indexes = [models.Index(fields=["shop", "is_active"])]

    def __str__(self):
        return self.name


class Supplier(models.Model):
    shop = models.ForeignKey(
        "authentication.Shop",
        on_delete=models.CASCADE,
        related_name="suppliers",
        verbose_name=_("shop"),
    )
    name = models.CharField(_("name"), max_length=200)
    contact_name = models.CharField(_("contact name"), max_length=150, blank=True)
    email = models.EmailField(_("email"), blank=True)
    phone = models.CharField(_("phone"), max_length=20, blank=True)
    address = models.TextField(_("address"), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("supplier")
        verbose_name_plural = _("suppliers")
        unique_together = [["shop", "name"]]

    def __str__(self):
        return self.name


class Product(models.Model):
    shop = models.ForeignKey(
        "authentication.Shop",
        on_delete=models.CASCADE,
        related_name="products",
        verbose_name=_("shop"),
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
        verbose_name=_("category"),
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
        verbose_name=_("supplier"),
    )
    name = models.CharField(_("name"), max_length=200)
    sku = models.CharField(_("SKU"), max_length=100)
    description = models.TextField(_("description"), blank=True)
    cost_price = models.DecimalField(
        _("cost price"), max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    selling_price = models.DecimalField(
        _("selling price"), max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    quantity_in_stock = models.PositiveIntegerField(_("quantity in stock"), default=0)
    reorder_level = models.PositiveIntegerField(_("reorder level"), default=10)
    image = models.ImageField(_("image"), upload_to="products/", blank=True, null=True)
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("product")
        verbose_name_plural = _("products")
        unique_together = [["shop", "sku"]]
        indexes = [
            models.Index(fields=["shop", "is_active"]),
            models.Index(fields=["shop", "category"]),
            models.Index(fields=["sku"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.sku})"

    @property
    def is_low_stock(self):
        return self.quantity_in_stock <= self.reorder_level

    @property
    def profit_margin(self):
        if self.cost_price and self.cost_price > 0:
            return round(
                ((self.selling_price - self.cost_price) / self.cost_price) * 100, 2
            )
        return None


class StockAdjustment(models.Model):
    """Immutable audit log for every stock change on a product."""

    class AdjustmentType(models.TextChoices):
        RESTOCK = "RESTOCK", _("Restock")
        SALE = "SALE", _("Sale")
        RETURN = "RETURN", _("Return")
        CORRECTION = "CORRECTION", _("Manual Correction")
        DAMAGE = "DAMAGE", _("Damage / Loss")

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="stock_adjustments",
        verbose_name=_("product"),
    )
    adjustment_type = models.CharField(
        _("type"), max_length=12, choices=AdjustmentType.choices
    )
    quantity_change = models.IntegerField(
        _("quantity change"),
        help_text=_("Positive to add stock, negative to remove."),
    )
    quantity_before = models.PositiveIntegerField(_("quantity before"))
    quantity_after = models.PositiveIntegerField(_("quantity after"))
    note = models.TextField(_("note"), blank=True)
    created_by = models.ForeignKey(
        "authentication.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="stock_adjustments",
        verbose_name=_("created by"),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("stock adjustment")
        verbose_name_plural = _("stock adjustments")

    def __str__(self):
        sign = "+" if self.quantity_change >= 0 else ""
        return f"{self.product} | {self.adjustment_type} | {sign}{self.quantity_change}"
