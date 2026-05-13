"""
Authentication URL configuration.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

from .views import LoginView, LogoutView, ProfileView, ChangePasswordView, ShopViewSet, SellerViewSet

router = DefaultRouter()
router.register(r"shops", ShopViewSet, basename="shop")
router.register(r"sellers", SellerViewSet, basename="seller")

urlpatterns = [
    # JWT
    path("token/", LoginView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("token/verify/", TokenVerifyView.as_view(), name="token_verify"),
    path("logout/", LogoutView.as_view(), name="logout"),

    # Profile
    path("me/", ProfileView.as_view(), name="profile"),
    path("change-password/", ChangePasswordView.as_view(), name="change_password"),

    # Shop and seller management (router)
    path("", include(router.urls)),
]
