"""
Expenses views.
"""

import logging
from django.db.models import Sum
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.mixins import AuditedShopMixin, ShopScopedMixin
from core.permissions import IsShopAdmin
from .models import ExpenseCategory, Expense
from .serializers import ExpenseCategorySerializer, ExpenseSerializer
from .filters import ExpenseFilter

logger = logging.getLogger("itemwise.expenses")


@extend_schema_view(
    list=extend_schema(tags=["expenses"], summary="List expense categories"),
    create=extend_schema(tags=["expenses"], summary="Create expense category"),
    retrieve=extend_schema(tags=["expenses"], summary="Get expense category"),
    partial_update=extend_schema(tags=["expenses"], summary="Update expense category"),
    destroy=extend_schema(tags=["expenses"], summary="Delete expense category"),
)
class ExpenseCategoryViewSet(ShopScopedMixin, viewsets.ModelViewSet):
    """
    Uses ShopScopedMixin (not AuditedShopMixin) because ExpenseCategory
    has no `created_by` field — shop injection only.
    """
    queryset = ExpenseCategory.objects.select_related("shop")
    serializer_class = ExpenseCategorySerializer
    permission_classes = [IsShopAdmin]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    search_fields = ["name"]
    ordering = ["name"]

    def perform_create(self, serializer):
        cat = serializer.save(shop=self.request.user.shop)
        logger.info("[%s] Created expense category '%s'", self.request.user.email, cat.name)


@extend_schema_view(
    list=extend_schema(tags=["expenses"], summary="List expenses"),
    create=extend_schema(tags=["expenses"], summary="Log an expense"),
    retrieve=extend_schema(tags=["expenses"], summary="Get expense detail"),
    partial_update=extend_schema(tags=["expenses"], summary="Update expense"),
    destroy=extend_schema(tags=["expenses"], summary="Delete expense"),
    summary=extend_schema(tags=["expenses"], summary="Expense summary by category"),
)
class ExpenseViewSet(AuditedShopMixin, viewsets.ModelViewSet):
    """
    AuditedShopMixin handles shop + created_by injection automatically.
    perform_create only adds the domain-specific log line.
    """
    queryset = Expense.objects.select_related("shop", "category", "created_by")
    serializer_class = ExpenseSerializer
    permission_classes = [IsShopAdmin]
    filterset_class = ExpenseFilter
    search_fields = ["description", "category__name"]
    ordering_fields = ["date", "amount", "created_at"]
    ordering = ["-date"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        # Let the mixin inject shop + created_by, then log
        expense = serializer.save(
            shop=self.request.user.shop,
            created_by=self.request.user,
        )
        logger.info(
            "[%s] Logged expense: '%s' — %s",
            self.request.user.email, expense.description[:40], expense.amount,
        )

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.filter_queryset(self.get_queryset())
        # Single DB round-trip: group by category and compute grand total together
        by_category = (
            qs.values("category__name")
            .annotate(total=Sum("amount"))
            .order_by("-total")
        )
        grand_total = qs.aggregate(total=Sum("amount"))["total"] or 0
        return Response({"grand_total": grand_total, "by_category": list(by_category)})
