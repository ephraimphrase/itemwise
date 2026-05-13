"""
Orders admin.
"""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Order, OrderItem, Return, ReturnItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = ("product", "quantity", "unit_price", "subtotal")
    readonly_fields = ("subtotal",)
    extra = 0
    autocomplete_fields = ["product"]


class ReturnItemInline(admin.TabularInline):
    model = ReturnItem
    fields = ("order_item", "quantity_returned")
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number", "customer_name", "shop", "created_by",
        "status", "total_amount", "item_count", "created_at",
    )
    list_filter = ("status", "shop")
    search_fields = ("order_number", "customer_name", "customer_email", "customer_phone")
    readonly_fields = ("order_number", "total_amount", "created_at", "updated_at", "created_by")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25
    list_select_related = ("shop", "created_by")
    inlines = [OrderItemInline]

    fieldsets = (
        (_("Order Info"), {"fields": ("shop", "order_number", "status", "created_by", "notes")}),
        (_("Customer"), {"fields": ("customer_name", "customer_email", "customer_phone")}),
        (_("Financials"), {"fields": ("total_amount",)}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    actions = ["mark_completed", "mark_cancelled"]

    @admin.display(description="Items")
    def item_count(self, obj):
        return obj.items.count()

    @admin.action(description="Mark selected orders as Completed")
    def mark_completed(self, request, queryset):
        updated = queryset.filter(status=Order.Status.PENDING).update(status=Order.Status.COMPLETED)
        self.message_user(request, f"{updated} order(s) marked as completed.")

    @admin.action(description="Mark selected orders as Cancelled")
    def mark_cancelled(self, request, queryset):
        updated = queryset.exclude(status=Order.Status.COMPLETED).update(status=Order.Status.CANCELLED)
        self.message_user(request, f"{updated} order(s) cancelled.")


@admin.register(Return)
class ReturnAdmin(admin.ModelAdmin):
    list_display = ("pk", "order", "status", "refund_amount", "processed_by", "created_at")
    list_filter = ("status",)
    search_fields = ("order__order_number", "order__customer_name", "reason")
    readonly_fields = ("created_at", "updated_at")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25
    list_select_related = ("order", "processed_by")
    inlines = [ReturnItemInline]
