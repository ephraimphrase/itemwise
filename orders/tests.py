"""
Tests for the orders app (Orders, Returns, Signals, Stock Deduction).
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from authentication.models import Shop
from inventory.models import Product, StockAdjustment
from .models import Order, Return

User = get_user_model()


class OrdersTests(APITestCase):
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
            name="Phone",
            sku="PHN-1",
            cost_price=200.00,
            selling_price=500.00,
            quantity_in_stock=20
        )

    def test_order_creation_calculates_total(self):
        self.client.force_authenticate(user=self.seller)
        url = reverse("order-list")
        data = {
            "customer_name": "John Doe",
            "items": [
                {"product": self.product.id, "quantity": 2}
            ]
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        order = Order.objects.first()
        self.assertEqual(order.total_amount, 1000.00)  # 2 * 500
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.created_by, self.seller)
        
        # Stock should NOT be deducted yet since it is PENDING
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity_in_stock, 20)

    def test_order_completion_deducts_stock(self):
        # Create pending order
        order = Order.objects.create(shop=self.shop, created_by=self.seller, customer_name="Jane")
        order.items.create(product=self.product, quantity=3, unit_price=500.00, subtotal=1500.00)
        order.recalculate_total()
        
        self.client.force_authenticate(user=self.admin)
        url = reverse("order-update-status", args=[order.id])
        response = self.client.patch(url, {"status": "completed"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify stock deducted
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity_in_stock, 17)
        
        # Verify audit log created
        adj = StockAdjustment.objects.get(product=self.product)
        self.assertEqual(adj.adjustment_type, "SALE")
        self.assertEqual(adj.quantity_change, -3)

    def test_return_processing_restocks_inventory(self):
        # Setup completed order
        order = Order.objects.create(shop=self.shop, created_by=self.seller, status="completed", customer_name="Jane")
        order_item = order.items.create(product=self.product, quantity=3, unit_price=500.00, subtotal=1500.00)
        self.product.quantity_in_stock = 17
        self.product.save()

        # Create Return request
        self.client.force_authenticate(user=self.seller)
        url = reverse("return-list")
        data = {
            "order": order.id,
            "reason": "Defective",
            "items": [
                {"order_item": order_item.id, "quantity_returned": 2}
            ]
        }
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return_id = Return.objects.first().id

        # Admin processes return
        self.client.force_authenticate(user=self.admin)
        process_url = reverse("return-process", args=[return_id])
        response = self.client.patch(process_url, {"status": "refunded", "refund_amount": 1000.00})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify stock restocked
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity_in_stock, 19) # 17 + 2

        # Verify audit log
        adj = StockAdjustment.objects.get(adjustment_type="RETURN")
        self.assertEqual(adj.quantity_change, 2)
