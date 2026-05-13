"""
Orders views.
"""

import logging
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.mixins import AuditedShopMixin, ShopScopedMixin
from core.permissions import IsShopMember, IsShopAdmin
from .models import Order, Return
from .serializers import (
    OrderSerializer,
    OrderCreateSerializer,
    OrderStatusUpdateSerializer,
    ReturnSerializer,
    ReturnCreateSerializer,
    ReturnProcessSerializer,
)
from .filters import OrderFilter, ReturnFilter

logger = logging.getLogger("itemwise.orders")


@extend_schema_view(
    list=extend_schema(tags=["orders"], summary="List orders"),
    create=extend_schema(tags=["orders"], summary="Create order"),
    retrieve=extend_schema(tags=["orders"], summary="Get order detail"),
    partial_update=extend_schema(tags=["orders"], summary="Update order"),
    update_status=extend_schema(tags=["orders"], summary="Update order status"),
)
class OrderViewSet(AuditedShopMixin, viewsets.ModelViewSet):
    queryset = (
        Order.objects
        .select_related("shop", "created_by")
        .prefetch_related("items__product")
        .order_by("-created_at")
    )
    permission_classes = [IsShopMember]
    filterset_class = OrderFilter
    search_fields = ["order_number", "customer_name", "customer_email", "customer_phone"]
    ordering_fields = ["created_at", "total_amount", "status"]
    ordering = ["-created_at"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset()
        # Sellers see only their own orders; shop admins see all shop orders
        if self.request.user.role == "seller":
            return qs.filter(created_by=self.request.user)
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer
        if self.action == "update_status":
            return OrderStatusUpdateSerializer
        return OrderSerializer

    def perform_create(self, serializer):
        order = serializer.save(
            shop=self.request.user.shop,
            created_by=self.request.user,
        )
        logger.info(
            "[%s] Created order %s for '%s' — total: %s",
            self.request.user.email, order.order_number,
            order.customer_name, order.total_amount,
        )

    @action(detail=True, methods=["patch"], url_path="update-status")
    def update_status(self, request, pk=None):
        order = self.get_object()
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        old_status = order.status
        order.status = serializer.validated_data["status"]
        order.save(update_fields=["status", "updated_at"])
        logger.info(
            "[%s] Order %s status changed: %s → %s",
            request.user.email, order.order_number, old_status, order.status,
        )
        return Response(OrderSerializer(order).data)


@extend_schema_view(
    list=extend_schema(tags=["orders"], summary="List return requests"),
    create=extend_schema(tags=["orders"], summary="Submit a return request"),
    retrieve=extend_schema(tags=["orders"], summary="Get return detail"),
    process=extend_schema(tags=["orders"], summary="Process a return (admin only)"),
)
class ReturnViewSet(ShopScopedMixin, viewsets.ModelViewSet):
    queryset = (
        Return.objects
        .select_related("order__shop", "order__created_by", "processed_by")
        .prefetch_related("items__order_item__product")
        .order_by("-created_at")
    )
    permission_classes = [IsShopMember]
    filterset_class = ReturnFilter
    search_fields = ["order__order_number", "order__customer_name", "reason"]
    ordering_fields = ["created_at", "status"]
    ordering = ["-created_at"]
    http_method_names = ["get", "post", "patch", "head", "options"]
    shop_field = "order__shop"

    def get_queryset(self):
        qs = super().get_queryset()
        # Sellers see only returns tied to their own orders
        if self.request.user.role == "seller":
            return qs.filter(order__created_by=self.request.user)
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return ReturnCreateSerializer
        if self.action == "process":
            return ReturnProcessSerializer
        return ReturnSerializer

    def perform_create(self, serializer):
        return_request = serializer.save()
        logger.info(
            "[%s] Submitted return request for order #%s",
            self.request.user.email, return_request.order.order_number
        )

    @action(detail=True, methods=["patch"], permission_classes=[IsShopAdmin])
    def process(self, request, pk=None):
        return_request = self.get_object()
        if return_request.status != Return.Status.PENDING:
            return Response(
                {"detail": "Only pending returns can be processed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = ReturnProcessSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return_request.status = serializer.validated_data["status"]
        return_request.refund_amount = serializer.validated_data.get("refund_amount")
        return_request.processed_by = request.user
        return_request.save()
        logger.info(
            "[%s] Processed return #%s → %s",
            request.user.email, return_request.pk, return_request.status,
        )
        return Response(ReturnSerializer(return_request).data)
