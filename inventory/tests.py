"""
Tests for the inventory app (Categories, Products, Stock Adjustments).
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from authentication.models import Shop
from .models import Category, Product

User = get_user_model()


class InventoryTests(APITestCase):
    def setUp(self):
        # Shop A
        self.shop_a = Shop.objects.create(name="Shop A")
        self.admin_a = User.objects.create_user(
            email="admin_a@shop.com", password="pwd", role=User.Role.ADMIN, shop=self.shop_a
        )
        self.category_a = Category.objects.create(shop=self.shop_a, name="Electronics")
        self.product_a = Product.objects.create(
            shop=self.shop_a,
            category=self.category_a,
            name="Laptop",
            sku="LAP-001",
            cost_price=500.00,
            selling_price=1000.00,
            quantity_in_stock=5,
            reorder_level=10
        )

        # Shop B
        self.shop_b = Shop.objects.create(name="Shop B")
        self.admin_b = User.objects.create_user(
            email="admin_b@shop.com", password="pwd", role=User.Role.ADMIN, shop=self.shop_b
        )
        self.product_b = Product.objects.create(
            shop=self.shop_b,
            name="Shoes",
            sku="SHOE-001",
            cost_price=20.00,
            selling_price=50.00,
            quantity_in_stock=100
        )

    def test_tenant_isolation_products(self):
        """Admin A should only see Shop A's products."""
        self.client.force_authenticate(user=self.admin_a)
        url = reverse("product-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["sku"], "LAP-001")

    def test_product_creation_injects_shop(self):
        self.client.force_authenticate(user=self.admin_a)
        url = reverse("product-list")
        data = {
            "name": "Mouse",
            "sku": "MOU-001",
            "cost_price": 10.00,
            "selling_price": 25.00,
            "quantity_in_stock": 50
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Verify it belongs to Shop A
        product = Product.objects.get(sku="MOU-001")
        self.assertEqual(product.shop, self.shop_a)

    def test_manual_stock_adjustment(self):
        self.client.force_authenticate(user=self.admin_a)
        url = reverse("product-adjust-stock", args=[self.product_a.id])
        data = {
            "adjustment_type": "RESTOCK",
            "quantity_change": 15,
            "note": "New shipment"
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.quantity_in_stock, 20)

    def test_low_stock_endpoint(self):
        self.client.force_authenticate(user=self.admin_a)
        url = reverse("product-low-stock")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Laptop has 5 in stock, reorder level is 10, so it's low stock
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Laptop")
