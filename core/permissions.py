"""
Custom DRF permission classes for the three-tier role hierarchy:
  - Platform Superadmin (is_superuser=True)
  - Shop Admin          (role='admin', has a shop)
  - Seller              (role='seller', has a shop)
"""

from rest_framework.permissions import BasePermission

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


class IsPlatformSuperAdmin(BasePermission):
    """Only Django superusers (the SaaS platform owner) may access."""
    message = "Only platform superadmins can perform this action."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


class IsShopAdmin(BasePermission):
    """User must be a shop admin (role='admin') affiliated with a shop."""
    message = "Only shop admins can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and not request.user.is_superuser
            and request.user.role == "admin"
            and request.user.shop_id is not None
        )


class IsSeller(BasePermission):
    """User must be a seller (role='seller') affiliated with a shop."""
    message = "Only sellers can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == "seller"
            and request.user.shop_id is not None
        )


class IsShopMember(BasePermission):
    """Any authenticated shop member (admin or seller) may access."""
    message = "You must be a member of a shop."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in ("admin", "seller")
            and request.user.shop_id is not None
        )


class IsShopAdminOrReadOnly(BasePermission):
    """
    Shop admins can do anything.
    Sellers can only perform safe (read) methods.
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.shop_id is None:
            return False
        if request.method in SAFE_METHODS:
            return request.user.role in ("admin", "seller")
        return request.user.role == "admin"


class IsOwnerOrShopAdmin(BasePermission):
    """
    Object-level permission:
      - The object's creator (created_by) may access it, OR
      - A shop admin in the same shop may access it.
    """

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_superuser:
            return True
        # Shop admin sees everything within their own shop
        if user.role == "admin":
            shop = getattr(obj, "shop", None)
            return shop is not None and shop.id == user.shop_id  # fix: was `shop_id` (NameError)
        # Seller sees only objects they created
        creator = getattr(obj, "created_by", None)
        return creator == user
