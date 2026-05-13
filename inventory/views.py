"""
Inventory views — full ViewSets with custom actions.
"""

import logging
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.mixins import ShopScopedMixin, AuditedShopMixin
from core.permissions import IsShopMember, IsShopAdminOrReadOnly
from .models import Category, Supplier, Product, StockAdjustment
from .serializers import (
    CategorySerializer,
    SupplierSerializer,
    ProductSerializer,
    StockAdjustmentSerializer,
    ManualStockAdjustmentSerializer,
)
from .filters import ProductFilter, StockAdjustmentFilter

logger = logging.getLogger("itemwise.inventory")


@extend_schema_view(
    list=extend_schema(tags=["inventory"], summary="List categories"),
    create=extend_schema(tags=["inventory"], summary="Create category"),
    retrieve=extend_schema(tags=["inventory"], summary="Get category"),
    partial_update=extend_schema(tags=["inventory"], summary="Update category"),
    destroy=extend_schema(tags=["inventory"], summary="Delete category"),
)
class CategoryViewSet(ShopScopedMixin, viewsets.ModelViewSet):
    queryset = Category.objects.select_related("shop").prefetch_related("products")
    serializer_class = CategorySerializer
    permission_classes = [IsShopAdminOrReadOnly]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]


@extend_schema_view(
    list=extend_schema(tags=["inventory"], summary="List suppliers"),
    create=extend_schema(tags=["inventory"], summary="Create supplier"),
    retrieve=extend_schema(tags=["inventory"], summary="Get supplier"),
    partial_update=extend_schema(tags=["inventory"], summary="Update supplier"),
    destroy=extend_schema(tags=["inventory"], summary="Delete supplier"),
)
class SupplierViewSet(ShopScopedMixin, viewsets.ModelViewSet):
    queryset = Supplier.objects.select_related("shop")
    serializer_class = SupplierSerializer
    permission_classes = [IsShopAdminOrReadOnly]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    search_fields = ["name", "contact_name", "email", "phone"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]


@extend_schema_view(
    list=extend_schema(tags=["inventory"], summary="List products"),
    create=extend_schema(tags=["inventory"], summary="Create product"),
    retrieve=extend_schema(tags=["inventory"], summary="Get product"),
    partial_update=extend_schema(tags=["inventory"], summary="Update product"),
    destroy=extend_schema(tags=["inventory"], summary="Delete product"),
    adjust_stock=extend_schema(tags=["inventory"], summary="Manually adjust stock"),
    stock_history=extend_schema(tags=["inventory"], summary="Get stock adjustment history"),
    low_stock=extend_schema(tags=["inventory"], summary="List low-stock products"),
)
class ProductViewSet(ShopScopedMixin, viewsets.ModelViewSet):
    queryset = (
        Product.objects
        .select_related("shop", "category", "supplier")
        .order_by("name")
    )
    serializer_class = ProductSerializer
    permission_classes = [IsShopMember]
    filterset_class = ProductFilter
    search_fields = ["name", "sku", "description", "category__name"]
    ordering_fields = ["name", "selling_price", "quantity_in_stock", "created_at"]
    ordering = ["name"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        product = serializer.save(shop=self.request.user.shop)
        logger.info(
            "[%s] Created product '%s' (sku=%s) in shop '%s'",
            self.request.user.email, product.name, product.sku, product.shop.name,
        )

    def perform_update(self, serializer):
        product = serializer.save()
        logger.info(
            "[%s] Updated product '%s' (id=%s)",
            self.request.user.email, product.name, product.id,
        )

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        logger.info(
            "[%s] Deactivated product '%s' (id=%s)",
            self.request.user.email, instance.name, instance.id,
        )

    @action(detail=True, methods=["post"], url_path="adjust-stock")
    def adjust_stock(self, request, pk=None):
        product = self.get_object()
        serializer = ManualStockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        qty_change = serializer.validated_data["quantity_change"]
        new_qty = product.quantity_in_stock + qty_change

        if new_qty < 0:
            return Response(
                {"detail": f"Cannot reduce stock below zero. Current stock: {product.quantity_in_stock}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        adj = StockAdjustment.objects.create(
            product=product,
            adjustment_type=serializer.validated_data["adjustment_type"],
            quantity_change=qty_change,
            quantity_before=product.quantity_in_stock,
            quantity_after=new_qty,
            note=serializer.validated_data.get("note", ""),
            created_by=request.user,
        )
        product.quantity_in_stock = new_qty
        product.save(update_fields=["quantity_in_stock"])

        logger.info(
            "[%s] Stock adjustment on '%s': %+d (now %d) — type=%s",
            request.user.email, product.name, qty_change, new_qty,
            adj.adjustment_type,
        )
        return Response(StockAdjustmentSerializer(adj).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="stock-history")
    def stock_history(self, request, pk=None):
        product = self.get_object()
        adjustments = (
            StockAdjustment.objects
            .filter(product=product)
            .select_related("created_by")
            .order_by("-created_at")
        )
        filterset = StockAdjustmentFilter(request.GET, queryset=adjustments)
        page = self.paginate_queryset(filterset.qs)
        if page is not None:
            return self.get_paginated_response(StockAdjustmentSerializer(page, many=True).data)
        return Response(StockAdjustmentSerializer(adjustments, many=True).data)

    @action(detail=False, methods=["get"], url_path="low-stock")
    def low_stock(self, request):
        from django.db.models import F
        # Filter entirely in the DB — no Python-side iteration needed
        products = (
            self.get_queryset()
            .filter(is_active=True, quantity_in_stock__lte=F("reorder_level"))
            .order_by("quantity_in_stock")
        )
        return Response(ProductSerializer(products, many=True).data)
