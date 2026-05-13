"""
Tests for the authentication app (users, shops, JWT, sellers).
"""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Shop

User = get_user_model()


class AuthenticationTests(APITestCase):
    def setUp(self):
        # Platform Superadmin
        self.superadmin = User.objects.create_superuser(
            email="superadmin@itemwise.com",
            password="adminpassword123",
            first_name="Super",
            last_name="Admin"
        )
        # Shop A setup
        self.shop_a = Shop.objects.create(name="Shop A")
        self.admin_a = User.objects.create_user(
            email="admin_a@shop.com",
            password="password123",
            first_name="Admin",
            last_name="A",
            role=User.Role.ADMIN,
            shop=self.shop_a
        )
        self.seller_a = User.objects.create_user(
            email="seller_a@shop.com",
            password="password123",
            first_name="Seller",
            last_name="A",
            role=User.Role.SELLER,
            shop=self.shop_a
        )
        # Shop B setup
        self.shop_b = Shop.objects.create(name="Shop B")
        self.admin_b = User.objects.create_user(
            email="admin_b@shop.com",
            password="password123",
            first_name="Admin",
            last_name="B",
            role=User.Role.ADMIN,
            shop=self.shop_b
        )

    def test_superadmin_can_create_shop_and_admin(self):
        self.client.force_authenticate(user=self.superadmin)
        url = reverse("shop-list")
        data = {
            "shop_name": "New Shop",
            "admin_first_name": "New",
            "admin_last_name": "Admin",
            "admin_email": "newadmin@shop.com",
            "admin_password": "StrongPassword123!"
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Shop.objects.count(), 3)
        self.assertTrue(User.objects.filter(email="newadmin@shop.com").exists())

    def test_shop_admin_cannot_create_shop(self):
        self.client.force_authenticate(user=self.admin_a)
        url = reverse("shop-list")
        response = self.client.post(url, {"shop_name": "Hacked Shop"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_shop_admin_can_create_seller(self):
        self.client.force_authenticate(user=self.admin_a)
        url = reverse("seller-list")
        data = {
            "first_name": "New",
            "last_name": "Seller",
            "email": "newseller@shop.com",
            "password": "StrongPassword123!"
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Verify seller belongs to admin's shop
        new_seller = User.objects.get(email="newseller@shop.com")
        self.assertEqual(new_seller.shop, self.shop_a)
        self.assertEqual(new_seller.role, User.Role.SELLER)

    def test_seller_cannot_create_seller(self):
        self.client.force_authenticate(user=self.seller_a)
        url = reverse("seller-list")
        response = self.client.post(url, {"email": "hacker@shop.com"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_shop_admin_seller_isolation(self):
        """Shop Admin A should only see sellers from Shop A."""
        self.client.force_authenticate(user=self.admin_a)
        url = reverse("seller-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        # Should only see Seller A
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["email"], self.seller_a.email)

    def test_jwt_claims(self):
        url = reverse("token_obtain_pair")
        data = {
            "email": "admin_a@shop.com",
            "password": "password123"
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        
        # Simple decode to verify custom claims exist in the returned 'user' dict
        user_data = response.data.get("user")
        self.assertEqual(user_data["role"], "admin")
        self.assertEqual(user_data["shop_id"], self.shop_a.id)
