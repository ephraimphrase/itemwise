"""
Reusable ViewSet mixins for shop-scoped data isolation.
"""

import logging

logger = logging.getLogger("itemwise.core")


class ShopScopedMixin:
    """
    Automatically scopes querysets to the requesting user's shop.

    - Superadmin  → unfiltered (sees everything across all shops)
    - Shop Admin  → filtered to their shop (all sellers' data within)
    - Seller      → filtered to their shop (shared inventory etc.)

    Override `shop_field` if the FK to Shop is not named 'shop'.
    """
    shop_field = "shop"

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.is_superuser:
            return qs
        return qs.filter(**{self.shop_field: user.shop})

    def perform_create(self, serializer):
        logger.info(
            "[%s] Creating %s",
            self.request.user.email,
            serializer.Meta.model.__name__,
        )
        serializer.save(shop=self.request.user.shop)


class AuditedShopMixin(ShopScopedMixin):
    """
    Like ShopScopedMixin but also stamps `created_by` on new objects.
    Use for models that track which user performed the action.
    """

    def perform_create(self, serializer):
        logger.info(
            "[%s] Creating %s",
            self.request.user.email,
            serializer.Meta.model.__name__,
        )
        serializer.save(
            shop=self.request.user.shop,
            created_by=self.request.user,
        )
