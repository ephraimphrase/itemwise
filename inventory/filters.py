"""
Inventory filters.
"""

import django_filters
from .models import Product, StockAdjustment


class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name="selling_price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="selling_price", lookup_expr="lte")
    min_stock = django_filters.NumberFilter(field_name="quantity_in_stock", lookup_expr="gte")
    max_stock = django_filters.NumberFilter(field_name="quantity_in_stock", lookup_expr="lte")
    category = django_filters.NumberFilter(field_name="category__id")
    supplier = django_filters.NumberFilter(field_name="supplier__id")
    is_active = django_filters.BooleanFilter(field_name="is_active")

    class Meta:
        model = Product
        fields = ["category", "supplier", "is_active", "min_price", "max_price", "min_stock", "max_stock"]


class StockAdjustmentFilter(django_filters.FilterSet):
    adjustment_type = django_filters.ChoiceFilter(choices=StockAdjustment.AdjustmentType.choices)
    from_date = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    to_date = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = StockAdjustment
        fields = ["adjustment_type", "from_date", "to_date"]
