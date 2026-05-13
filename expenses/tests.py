"""
Tests for the expenses app.
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from authentication.models import Shop
from .models import ExpenseCategory, Expense

User = get_user_model()


class ExpensesTests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name="Test Shop")
        self.admin = User.objects.create_user(
            email="admin@shop.com", password="pwd", role=User.Role.ADMIN, shop=self.shop
        )
        self.seller = User.objects.create_user(
            email="seller@shop.com", password="pwd", role=User.Role.SELLER, shop=self.shop
        )
        self.category = ExpenseCategory.objects.create(shop=self.shop, name="Utilities")

    def test_admin_can_create_expense(self):
        self.client.force_authenticate(user=self.admin)
        url = reverse("expense-list")
        data = {
            "category": self.category.id,
            "description": "Electric Bill",
            "amount": "150.00",
            "date": "2024-01-01",
            "status": "paid"
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        expense = Expense.objects.first()
        self.assertEqual(expense.shop, self.shop)
        self.assertEqual(expense.created_by, self.admin)

    def test_seller_cannot_access_expenses(self):
        self.client.force_authenticate(user=self.seller)
        url = reverse("expense-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_expense_summary(self):
        Expense.objects.create(shop=self.shop, category=self.category, created_by=self.admin, description="E1", amount=100.00, date="2024-01-01")
        Expense.objects.create(shop=self.shop, category=self.category, created_by=self.admin, description="E2", amount=200.00, date="2024-01-02")
        
        self.client.force_authenticate(user=self.admin)
        url = reverse("expense-summary")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["grand_total"], 300.00)
        self.assertEqual(response.data["by_category"][0]["category__name"], "Utilities")
        self.assertEqual(response.data["by_category"][0]["total"], 300.00)
