"""
Orders serializers.
"""

from rest_framework import serializers
from .models import Order, OrderItem, Return, ReturnItem


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "product", "product_name", "quantity", "unit_price", "subtotal"]
        read_only_fields = ["id", "subtotal"]

    def get_product_name(self, obj):
        return obj.product.name


class OrderItemCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["product", "quantity"]

    def validate(self, attrs):
        product = attrs["product"]
        quantity = attrs["quantity"]
        if product.quantity_in_stock < quantity:
            raise serializers.ValidationError(
                {
                    "quantity": (
                        f"Insufficient stock for '{product.name}'. "
                        f"Available: {product.quantity_in_stock}."
                    )
                }
            )
        return attrs


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    created_by_name = serializers.SerializerMethodField()
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "order_number", "customer_name", "customer_email", "customer_phone",
            "status", "total_amount", "notes",
            "items", "item_count",
            "created_by", "created_by_name",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "order_number", "total_amount", "created_by", "created_at", "updated_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else None

    def get_item_count(self, obj):
        return obj.items.count()


class OrderCreateSerializer(serializers.ModelSerializer):
    items = OrderItemCreateSerializer(many=True)

    class Meta:
        model = Order
        fields = [
            "customer_name", "customer_email", "customer_phone",
            "notes", "items",
        ]

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("An order must have at least one item.")
        return value

    def create(self, validated_data):
        items_data = validated_data.pop("items")
        order = Order.objects.create(**validated_data)
        # Build items in one bulk_create call instead of N individual inserts
        order_items = [
            OrderItem(
                order=order,
                product=item_data["product"],
                quantity=item_data["quantity"],
                unit_price=item_data["product"].selling_price,
                subtotal=item_data["quantity"] * item_data["product"].selling_price,
            )
            for item_data in items_data
        ]
        OrderItem.objects.bulk_create(order_items)
        # Compute total in-memory from the just-created items
        order.total_amount = sum(oi.subtotal for oi in order_items)
        order.save(update_fields=["total_amount"])
        return order


class OrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)


class ReturnItemSerializer(serializers.ModelSerializer):
    product_name = serializers.SerializerMethodField()

    class Meta:
        model = ReturnItem
        fields = ["id", "order_item", "product_name", "quantity_returned"]
        read_only_fields = ["id"]

    def get_product_name(self, obj):
        return obj.order_item.product.name


class ReturnSerializer(serializers.ModelSerializer):
    items = ReturnItemSerializer(many=True, read_only=True)
    order_number = serializers.SerializerMethodField()
    processed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Return
        fields = [
            "id", "order", "order_number", "reason",
            "status", "refund_amount",
            "processed_by", "processed_by_name",
            "items", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "refund_amount",
            "processed_by", "created_at", "updated_at",
        ]

    def get_order_number(self, obj):
        return obj.order.order_number

    def get_processed_by_name(self, obj):
        return obj.processed_by.get_full_name() if obj.processed_by else None


class ReturnCreateSerializer(serializers.ModelSerializer):
    items = ReturnItemSerializer(many=True)

    class Meta:
        model = Return
        fields = ["order", "reason", "items"]

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("A return must include at least one item.")
        return value

    def create(self, validated_data):
        items_data = validated_data.pop("items")
        return_request = Return.objects.create(**validated_data)
        ReturnItem.objects.bulk_create([
            ReturnItem(return_request=return_request, **item_data)
            for item_data in items_data
        ])
        return return_request


class ReturnProcessSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[Return.Status.APPROVED, Return.Status.REJECTED, Return.Status.REFUNDED]
    )
    refund_amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, allow_null=True
    )

    def validate(self, attrs):
        if attrs["status"] == Return.Status.REFUNDED and not attrs.get("refund_amount"):
            raise serializers.ValidationError(
                {"refund_amount": "Refund amount is required when status is 'refunded'."}
            )
        return attrs
