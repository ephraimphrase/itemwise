"""
Inventory serializers.
"""

from rest_framework import serializers
from .models import Category, Supplier, Product, StockAdjustment


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "description", "image", "is_active", "product_count", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_product_count(self, obj):
        return obj.products.filter(is_active=True).count()


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id", "name", "contact_name", "email", "phone", "address", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.SerializerMethodField()
    supplier_name = serializers.SerializerMethodField()
    is_low_stock = serializers.SerializerMethodField()
    profit_margin = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "name", "sku", "description",
            "category", "category_name",
            "supplier", "supplier_name",
            "cost_price", "selling_price", "profit_margin",
            "quantity_in_stock", "reorder_level", "is_low_stock",
            "image", "is_active",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_category_name(self, obj):
        return obj.category.name if obj.category else None

    def get_supplier_name(self, obj):
        return obj.supplier.name if obj.supplier else None

    def get_is_low_stock(self, obj):
        return obj.is_low_stock

    def get_profit_margin(self, obj):
        return obj.profit_margin

    def validate(self, attrs):
        if attrs.get("selling_price", 0) < attrs.get("cost_price", 0):
            raise serializers.ValidationError(
                {"selling_price": "Selling price cannot be less than cost price."}
            )
        return attrs


class StockAdjustmentSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()
    product_name = serializers.SerializerMethodField()

    class Meta:
        model = StockAdjustment
        fields = [
            "id", "product", "product_name", "adjustment_type",
            "quantity_change", "quantity_before", "quantity_after",
            "note", "created_by", "created_by_name", "created_at",
        ]
        read_only_fields = [
            "id", "quantity_before", "quantity_after",
            "created_by", "created_at",
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else None

    def get_product_name(self, obj):
        return obj.product.name


class ManualStockAdjustmentSerializer(serializers.Serializer):
    """Used for the `adjust-stock` custom action."""
    adjustment_type = serializers.ChoiceField(choices=StockAdjustment.AdjustmentType.choices)
    quantity_change = serializers.IntegerField()
    note = serializers.CharField(required=False, allow_blank=True)

    def validate_quantity_change(self, value):
        if value == 0:
            raise serializers.ValidationError("Quantity change cannot be zero.")
        return value
