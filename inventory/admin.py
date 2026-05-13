"""
Inventory admin.
"""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Category, Supplier, Product, StockAdjustment


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "shop", "is_active", "product_count", "created_at")
    list_filter = ("is_active", "shop")
    search_fields = ("name", "description")
    list_select_related = ("shop",)
    list_per_page = 25

    @admin.display(description="Products")
    def product_count(self, obj):
        return obj.products.filter(is_active=True).count()


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "shop", "contact_name", "email", "phone", "created_at")
    list_filter = ("shop",)
    search_fields = ("name", "contact_name", "email", "phone")
    list_select_related = ("shop",)
    list_per_page = 25


class StockAdjustmentInline(admin.TabularInline):
    model = StockAdjustment
    fields = ("adjustment_type", "quantity_change", "quantity_before", "quantity_after", "note", "created_by", "created_at")
    readonly_fields = ("quantity_before", "quantity_after", "created_by", "created_at")
    extra = 0
    can_delete = False
    ordering = ("-created_at",)
    max_num = 10


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "name", "sku", "shop", "category", "selling_price",
        "quantity_in_stock", "reorder_level", "is_low_stock_display", "is_active",
    )
    list_filter = ("is_active", "shop", "category")
    search_fields = ("name", "sku", "description")
    list_select_related = ("shop", "category", "supplier")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("name",)
    list_per_page = 25
    date_hierarchy = "created_at"
    inlines = [StockAdjustmentInline]

    fieldsets = (
        (_("Basic Info"), {"fields": ("shop", "name", "sku", "description", "image", "is_active")}),
        (_("Classification"), {"fields": ("category", "supplier")}),
        (_("Pricing"), {"fields": ("cost_price", "selling_price")}),
        (_("Stock"), {"fields": ("quantity_in_stock", "reorder_level")}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    @admin.display(description="Low Stock?", boolean=True)
    def is_low_stock_display(self, obj):
        return obj.is_low_stock


@admin.register(StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display = ("product", "adjustment_type", "quantity_change", "quantity_before", "quantity_after", "created_by", "created_at")
    list_filter = ("adjustment_type",)
    search_fields = ("product__name", "product__sku", "note")
    readonly_fields = ("product", "adjustment_type", "quantity_change", "quantity_before", "quantity_after", "created_by", "created_at")
    ordering = ("-created_at",)
    list_per_page = 30
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False  # Adjustments are created programmatically only

    def has_change_permission(self, request, obj=None):
        return False  # Immutable audit log
