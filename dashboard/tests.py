"""
Tests for the dashboard app (Analytics).
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from authentication.models import Shop
from inventory.models import Product
from orders.models import Order

User = get_user_model()


class DashboardTests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name="Test Shop")
        self.admin = User.objects.create_user(
            email="admin@shop.com", password="pwd", role=User.Role.ADMIN, shop=self.shop
        )
        self.seller = User.objects.create_user(
            email="seller@shop.com", password="pwd", role=User.Role.SELLER, shop=self.shop
        )
        self.product = Product.objects.create(
            shop=self.shop,
            name="Tablet",
            sku="TAB",
            cost_price=100.00,
            selling_price=300.00,
            quantity_in_stock=5, # Low stock (reorder is 10)
            reorder_level=10
        )
        
        # Create completed order for seller
        self.order = Order.objects.create(
            shop=self.shop, created_by=self.seller, customer_name="C1", status="completed", total_amount=600.00
        )

    def test_seller_dashboard_summary(self):
        self.client.force_authenticate(user=self.seller)
        url = reverse("seller-dashboard-summary")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_revenue"], 600.00)
        self.assertEqual(response.data["total_orders"], 1)

    def test_admin_dashboard_summary(self):
        self.client.force_authenticate(user=self.admin)
        url = reverse("admin-dashboard-summary")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_revenue"], 600.00)
        self.assertEqual(response.data["inventory_value"], 500.00) # 5 * 100
        self.assertEqual(response.data["low_stock_count"], 1)
        self.assertEqual(response.data["total_sellers"], 1)
