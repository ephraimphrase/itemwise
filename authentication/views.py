"""
Authentication views.
"""

import logging
from django.contrib.auth import get_user_model
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from drf_spectacular.utils import extend_schema, extend_schema_view

from core.permissions import IsPlatformSuperAdmin, IsShopAdmin
from .models import Shop
from .serializers import (
    CustomTokenObtainPairSerializer,
    ShopSerializer,
    ShopCreateSerializer,
    UserSerializer,
    SellerCreateSerializer,
    ChangePasswordSerializer,
    AdminResetPasswordSerializer,
)

logger = logging.getLogger("itemwise.auth")
shops_logger = logging.getLogger("itemwise.shops")
User = get_user_model()


# ─── JWT Login ────────────────────────────────────────────────────────────────

@extend_schema(tags=["auth"])
class LoginView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


@extend_schema(tags=["auth"])
class LogoutView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data["refresh"]
            token = RefreshToken(refresh_token)
            token.blacklist()
            logger.info("[%s] Logged out", request.user.email)
            return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)
        except Exception:
            return Response({"detail": "Invalid token."}, status=status.HTTP_400_BAD_REQUEST)


# ─── Profile ──────────────────────────────────────────────────────────────────

@extend_schema(tags=["auth"])
class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


@extend_schema(tags=["auth"])
class ChangePasswordView(generics.GenericAPIView):
    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password changed successfully."})


# ─── Shop Management (Platform Superadmin) ────────────────────────────────────

@extend_schema_view(
    list=extend_schema(tags=["shops"], summary="List all shops"),
    retrieve=extend_schema(tags=["shops"], summary="Get shop detail"),
    create=extend_schema(tags=["shops"], summary="Create shop + admin"),
    partial_update=extend_schema(tags=["shops"], summary="Update shop"),
    toggle_status=extend_schema(tags=["shops"], summary="Activate or suspend shop"),
)
class ShopViewSet(viewsets.ModelViewSet):
    queryset = Shop.objects.all().order_by("-created_at")
    permission_classes = [IsPlatformSuperAdmin]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_serializer_class(self):
        if self.action == "create":
            return ShopCreateSerializer
        return ShopSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        shops_logger.info(
            "[superadmin] Created shop '%s' (id=%s)",
            result["shop"].name, result["shop"].id,
        )
        return Response(
            {
                "shop": ShopSerializer(result["shop"]).data,
                "admin": UserSerializer(result["admin"]).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["patch"], url_path="toggle-status")
    def toggle_status(self, request, pk=None):
        shop = self.get_object()
        if shop.subscription_status == Shop.SubscriptionStatus.ACTIVE:
            shop.subscription_status = Shop.SubscriptionStatus.SUSPENDED
            msg = "suspended"
        else:
            shop.subscription_status = Shop.SubscriptionStatus.ACTIVE
            msg = "activated"
        shop.save(update_fields=["subscription_status"])
        shops_logger.info("[superadmin] Shop '%s' %s", shop.name, msg)
        return Response({"detail": f"Shop '{shop.name}' has been {msg}.", "status": shop.subscription_status})


# ─── Seller Management (Shop Admin) ───────────────────────────────────────────

@extend_schema_view(
    list=extend_schema(tags=["sellers"], summary="List sellers in shop"),
    create=extend_schema(tags=["sellers"], summary="Add seller to shop"),
    retrieve=extend_schema(tags=["sellers"], summary="Get seller detail"),
    partial_update=extend_schema(tags=["sellers"], summary="Update seller"),
    reset_password=extend_schema(tags=["sellers"], summary="Reset seller password"),
)
class SellerViewSet(viewsets.ModelViewSet):
    """Shop admin manages their own sellers."""
    serializer_class = SellerCreateSerializer
    permission_classes = [IsShopAdmin]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return (
            User.objects
            .filter(shop=self.request.user.shop, role=User.Role.SELLER)
            .select_related("shop")
            .order_by("first_name")
        )

    def get_serializer_class(self):
        if self.action in ("list", "retrieve", "partial_update"):
            return UserSerializer
        return SellerCreateSerializer

    def perform_destroy(self, instance):
        # Soft-delete: deactivate rather than hard delete
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        logger.info(
            "[%s] Deactivated seller %s",
            self.request.user.email, instance.email,
        )

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        seller = self.get_object()
        serializer = AdminResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        seller.set_password(serializer.validated_data["new_password"])
        seller.save()
        logger.info(
            "[%s] Reset password for seller %s",
            request.user.email, seller.email,
        )
        return Response({"detail": "Password reset successfully."})
