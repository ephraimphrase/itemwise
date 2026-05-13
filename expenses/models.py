"""
Expenses models: ExpenseCategory and Expense.
"""

from django.db import models
from django.core.validators import MinValueValidator
from django.utils.translation import gettext_lazy as _


class ExpenseCategory(models.Model):
    shop = models.ForeignKey(
        "authentication.Shop",
        on_delete=models.CASCADE,
        related_name="expense_categories",
        verbose_name=_("shop"),
    )
    name = models.CharField(_("name"), max_length=100)
    description = models.TextField(_("description"), blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("expense category")
        verbose_name_plural = _("expense categories")
        unique_together = [["shop", "name"]]

    def __str__(self):
        return self.name


class Expense(models.Model):

    class Status(models.TextChoices):
        PAID = "paid", _("Paid")
        PENDING = "pending", _("Pending")

    shop = models.ForeignKey(
        "authentication.Shop",
        on_delete=models.CASCADE,
        related_name="expenses",
        verbose_name=_("shop"),
    )
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expenses",
        verbose_name=_("category"),
    )
    description = models.TextField(_("description"))
    amount = models.DecimalField(
        _("amount"), max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    date = models.DateField(_("date"))
    status = models.CharField(
        _("status"), max_length=10,
        choices=Status.choices, default=Status.PAID,
    )
    created_by = models.ForeignKey(
        "authentication.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="expenses",
        verbose_name=_("created by"),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        verbose_name = _("expense")
        verbose_name_plural = _("expenses")
        indexes = [
            models.Index(fields=["shop", "date"]),
            models.Index(fields=["shop", "category"]),
        ]

    def __str__(self):
        return f"{self.description[:50]} — {self.amount}"
