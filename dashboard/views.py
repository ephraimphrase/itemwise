"""
Dashboard views — aggregated analytics for Shop Admin and Seller.
"""

import logging
from datetime import timedelta

from django.db.models import Sum, Count, Avg, F, ExpressionWrapper, DecimalField
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiParameter

from core.permissions import IsShopAdmin, IsShopMember
from inventory.models import Product
from orders.models import Order, Return

logger = logging.getLogger("itemwise.dashboard")  # fix: was "itemwise.orders"


def _start_date(period: str):
    today = timezone.now().date()
    if period == "7d":
        return today - timedelta(days=6)
    if period == "90d":
        return today - timedelta(days=89)
    return today - timedelta(days=29)  # default 30d


class SellerDashboardSummaryView(APIView):
    permission_classes = [IsShopMember]

    @extend_schema(tags=["dashboard"], summary="Seller dashboard summary")
    def get(self, request):
        shop = request.user.shop
        seller = request.user
        today = timezone.now().date()

        orders_qs = Order.objects.filter(shop=shop, created_by=seller)
        completed = orders_qs.filter(status=Order.Status.COMPLETED)

        return Response({
            "total_revenue": completed.aggregate(t=Sum("total_amount"))["t"] or 0,
            "total_orders": orders_qs.count(),
            "orders_today": orders_qs.filter(created_at__date=today).count(),
            "avg_order_value": completed.aggregate(a=Avg("total_amount"))["a"] or 0,
            # DB-level low-stock count: quantity_in_stock <= reorder_level
            "low_stock_count": Product.objects.filter(
                shop=shop,
                is_active=True,
                quantity_in_stock__lte=F("reorder_level"),
            ).count(),
        })


class SellerSalesChartView(APIView):
    permission_classes = [IsShopMember]

    @extend_schema(
        tags=["dashboard"],
        summary="Seller sales chart",
        parameters=[OpenApiParameter("period", str, description="7d | 30d | 90d")],
    )
    def get(self, request):
        period = request.query_params.get("period", "30d")
        start = _start_date(period)
        # TruncDate replaces the deprecated .extra(select={"day": "DATE(...)"})
        data = (
            Order.objects
            .filter(
                shop=request.user.shop,
                created_by=request.user,
                status=Order.Status.COMPLETED,
                created_at__date__gte=start,
            )
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(revenue=Sum("total_amount"), count=Count("id"))
            .order_by("day")
        )
        return Response(list(data))


class AdminDashboardSummaryView(APIView):
    permission_classes = [IsShopAdmin]

    @extend_schema(tags=["dashboard"], summary="Shop admin dashboard summary")
    def get(self, request):
        shop = request.user.shop
        today = timezone.now().date()

        orders_qs = Order.objects.filter(shop=shop)
        completed = orders_qs.filter(status=Order.Status.COMPLETED)
        pending_returns = Return.objects.filter(
            order__shop=shop, status=Return.Status.PENDING
        ).count()

        from django.db.models import Q
        inventory_agg = Product.objects.filter(shop=shop, is_active=True).aggregate(
            inventory_value=Sum(
                ExpressionWrapper(
                    F("quantity_in_stock") * F("cost_price"),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                )
            ),
            low_stock_count=Count(
                "id",
                filter=Q(quantity_in_stock__lte=F("reorder_level")),
            ),
        )

        return Response({
            "total_revenue": completed.aggregate(t=Sum("total_amount"))["t"] or 0,
            "total_orders": orders_qs.count(),
            "orders_today": orders_qs.filter(created_at__date=today).count(),
            "avg_order_value": completed.aggregate(a=Avg("total_amount"))["a"] or 0,
            "pending_returns": pending_returns,
            "inventory_value": float(inventory_agg["inventory_value"] or 0),
            "low_stock_count": inventory_agg["low_stock_count"] or 0,
            "total_sellers": shop.members.filter(role="seller", is_active=True).count(),
        })


class AdminSalesChartView(APIView):
    permission_classes = [IsShopAdmin]

    @extend_schema(
        tags=["dashboard"],
        summary="Shop-wide sales chart",
        parameters=[OpenApiParameter("period", str, description="7d | 30d | 90d")],
    )
    def get(self, request):
        period = request.query_params.get("period", "30d")
        start = _start_date(period)
        data = (
            Order.objects
            .filter(
                shop=request.user.shop,
                status=Order.Status.COMPLETED,
                created_at__date__gte=start,
            )
            .annotate(day=TruncDate("created_at"))
            .values("day")
            .annotate(revenue=Sum("total_amount"), count=Count("id"))
            .order_by("day")
        )
        return Response(list(data))


class AdminTopSellersView(APIView):
    permission_classes = [IsShopAdmin]

    @extend_schema(tags=["dashboard"], summary="Revenue breakdown per seller in the shop")
    def get(self, request):
        data = (
            Order.objects
            .filter(shop=request.user.shop, status=Order.Status.COMPLETED)
            .values("created_by__first_name", "created_by__last_name", "created_by__email")
            .annotate(total_revenue=Sum("total_amount"), order_count=Count("id"))
            .order_by("-total_revenue")
        )
        return Response(list(data))


class AdminAlertsView(APIView):
    permission_classes = [IsShopAdmin]

    @extend_schema(tags=["dashboard"], summary="Low-stock alerts across the entire shop")
    def get(self, request):
        # Filter entirely in the DB — no Python-side loop needed
        products = (
            Product.objects
            .filter(
                shop=request.user.shop,
                is_active=True,
                quantity_in_stock__lte=F("reorder_level"),
            )
            .select_related("category")
            .values("id", "name", "sku", "quantity_in_stock", "reorder_level", "category__name")
            .order_by("quantity_in_stock")
        )
        results = [
            {
                "id": p["id"],
                "name": p["name"],
                "sku": p["sku"],
                "quantity_in_stock": p["quantity_in_stock"],
                "reorder_level": p["reorder_level"],
                "category": p["category__name"],
            }
            for p in products
        ]
        return Response({"count": len(results), "results": results})
