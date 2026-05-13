"""
Tests for the core app (permissions, pagination, exceptions, and mixins).
"""

from django.contrib.auth import get_user_model
from django.urls import path
from rest_framework import status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.test import APITestCase

from authentication.models import Shop
from core.exceptions import custom_exception_handler
from core.permissions import (
    IsPlatformSuperAdmin, IsShopAdmin, IsSeller, IsShopMember, IsShopAdminOrReadOnly
)
from core.pagination import StandardPagination

User = get_user_model()


from rest_framework.decorators import api_view, permission_classes, authentication_classes

# Dummy view to test custom exception handler
@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def trigger_error_view(request):
    raise ValidationError({"field": ["This field is required."]})


# Dummy view to test unhandled 500 error
@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def trigger_500_error_view(request):
    # Raise a standard Python exception to simulate a 500 crash
    raise ValueError("A terrible crash occurred.")


class CoreTests(APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Add dummy views to URLconf dynamically for testing
        from django.urls import set_urlconf
        from django.conf.urls import include
        from itemwise.urls import urlpatterns
        
        # We append test URLs to the existing urlpatterns
        cls.original_urls = list(urlpatterns)
        urlpatterns.extend([
            path("test-400/", trigger_error_view),
            path("test-500/", trigger_500_error_view),
        ])

    @classmethod
    def tearDownClass(cls):
        from itemwise.urls import urlpatterns
        urlpatterns.clear()
        urlpatterns.extend(cls.original_urls)
        super().tearDownClass()

    def setUp(self):
        self.shop = Shop.objects.create(name="Core Shop")
        self.superadmin = User.objects.create_superuser(
            email="super@core.com", password="pwd", first_name="Super"
        )
        self.admin = User.objects.create_user(
            email="admin@core.com", password="pwd", role=User.Role.ADMIN, shop=self.shop
        )
        self.seller = User.objects.create_user(
            email="seller@core.com", password="pwd", role=User.Role.SELLER, shop=self.shop
        )
        # User without a shop
        self.stranger = User.objects.create_user(
            email="stranger@core.com", password="pwd", role=User.Role.SELLER
        )

    def test_custom_exception_handler_validation_error(self):
        """Test that DRF ValidationErrors are wrapped in our custom JSON envelope."""
        response = self.client.get("/test-400/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        data = response.data
        
        self.assertFalse(data["success"])
        self.assertIn("error", data)
        self.assertEqual(data["error"]["code"], 400)
        self.assertEqual(data["error"]["message"], "field: This field is required.")
        self.assertIn("details", data["error"])

    def test_custom_exception_handler_500_error(self):
        """Test that unhandled Python exceptions return a 500 JSON envelope."""
        response = self.client.get("/test-500/")
        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        data = response.data
        
        self.assertFalse(data["success"])
        self.assertIn("error", data)
        self.assertEqual(data["error"]["code"], 500)
        self.assertEqual(data["error"]["message"], "An unexpected error occurred. Please try again.")

    def test_permissions_is_platform_superadmin(self):
        perm = IsPlatformSuperAdmin()
        class DummyRequest: pass
        
        req = DummyRequest()
        req.user = self.superadmin
        self.assertTrue(perm.has_permission(req, None))
        
        req.user = self.admin
        self.assertFalse(perm.has_permission(req, None))

    def test_permissions_is_shop_admin(self):
        perm = IsShopAdmin()
        class DummyRequest: pass
        req = DummyRequest()
        
        req.user = self.admin
        self.assertTrue(perm.has_permission(req, None))
        
        req.user = self.seller
        self.assertFalse(perm.has_permission(req, None))
        
        req.user = self.superadmin
        self.assertFalse(perm.has_permission(req, None))

    def test_permissions_is_seller(self):
        perm = IsSeller()
        class DummyRequest: pass
        req = DummyRequest()
        
        req.user = self.seller
        self.assertTrue(perm.has_permission(req, None))
        
        req.user = self.admin
        self.assertFalse(perm.has_permission(req, None))

    def test_permissions_is_shop_member(self):
        perm = IsShopMember()
        class DummyRequest: pass
        req = DummyRequest()
        
        req.user = self.admin
        self.assertTrue(perm.has_permission(req, None))
        
        req.user = self.seller
        self.assertTrue(perm.has_permission(req, None))
        
        req.user = self.stranger
        self.assertFalse(perm.has_permission(req, None))
        
        req.user = self.superadmin
        self.assertFalse(perm.has_permission(req, None))

    def test_permissions_is_shop_admin_or_read_only(self):
        perm = IsShopAdminOrReadOnly()
        class DummyRequest: pass
        req = DummyRequest()
        req.method = "GET"
        
        req.user = self.seller
        self.assertTrue(perm.has_permission(req, None)) # Read allowed
        
        req.method = "POST"
        self.assertFalse(perm.has_permission(req, None)) # Write forbidden
        
        req.user = self.admin
        self.assertTrue(perm.has_permission(req, None)) # Admin write allowed

    def test_standard_pagination_envelope(self):
        """Test that the pagination envelope follows the custom schema."""
        # Use a live endpoint that relies on StandardPagination (like products)
        self.client.force_authenticate(user=self.admin)
        from django.urls import reverse
        response = self.client.get(reverse("product-list"))
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("count", response.data)
        self.assertIn("total_pages", response.data)
        self.assertIn("current_page", response.data)
        self.assertIn("next", response.data)
        self.assertIn("previous", response.data)
        self.assertIn("results", response.data)
