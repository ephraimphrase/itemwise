"""
Expenses admin.
"""

from django.contrib import admin
from .models import ExpenseCategory, Expense


@admin.register(ExpenseCategory)
class ExpenseCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "shop", "expense_count")
    list_filter = ("shop",)
    search_fields = ("name",)
    list_select_related = ("shop",)

    @admin.display(description="Expenses")
    def expense_count(self, obj):
        return obj.expenses.count()


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("description_short", "shop", "category", "amount", "date", "status", "created_by")
    list_filter = ("status", "category", "shop")
    search_fields = ("description", "category__name")
    date_hierarchy = "date"
    list_select_related = ("shop", "category", "created_by")
    readonly_fields = ("created_at", "updated_at", "created_by")
    ordering = ("-date",)
    list_per_page = 25

    @admin.display(description="Description")
    def description_short(self, obj):
        return obj.description[:60]
