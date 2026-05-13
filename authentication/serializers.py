"""
Authentication serializers.
"""

import logging
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.utils.text import slugify
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Shop

logger = logging.getLogger("itemwise.auth")
User = get_user_model()


# ─── JWT ──────────────────────────────────────────────────────────────────────

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Adds role, shop_id, and shop_name to the JWT payload."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["full_name"] = user.get_full_name()
        token["role"] = user.role
        token["shop_id"] = user.shop_id
        token["shop_name"] = user.shop.name if user.shop else None
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user
        logger.info("[%s] Logged in successfully (role=%s, shop=%s)", user.email, user.role, user.shop_id)
        data["user"] = {
            "id": user.id,
            "email": user.email,
            "full_name": user.get_full_name(),
            "role": user.role,
            "shop_id": user.shop_id,
            "shop_name": user.shop.name if user.shop else None,
        }
        return data


# ─── Shop ─────────────────────────────────────────────────────────────────────

class ShopSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Shop
        fields = [
            "id", "name", "slug", "address", "phone", "logo",
            "subscription_plan", "subscription_status",
            "is_active", "member_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at"]

    def get_member_count(self, obj):
        return obj.members.filter(is_active=True).count()

    def create(self, validated_data):
        name = validated_data.get("name", "")
        base_slug = slugify(name)
        slug = base_slug
        counter = 1
        while Shop.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1
        validated_data["slug"] = slug
        return super().create(validated_data)


class ShopCreateSerializer(serializers.Serializer):
    """Used by the platform superadmin to create a shop + its admin in one shot."""
    shop_name = serializers.CharField(max_length=200)
    shop_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    shop_address = serializers.CharField(required=False, allow_blank=True)
    subscription_plan = serializers.ChoiceField(
        choices=Shop.SubscriptionPlan.choices, default=Shop.SubscriptionPlan.FREE
    )
    # Shop admin credentials
    admin_first_name = serializers.CharField(max_length=150)
    admin_last_name = serializers.CharField(max_length=150)
    admin_email = serializers.EmailField()
    admin_password = serializers.CharField(write_only=True)

    def validate_admin_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def create(self, validated_data):
        shop_name = validated_data["shop_name"]
        base_slug = slugify(shop_name)
        slug = base_slug
        i = 1
        while Shop.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{i}"
            i += 1

        shop = Shop.objects.create(
            name=shop_name,
            slug=slug,
            phone=validated_data.get("shop_phone", ""),
            address=validated_data.get("shop_address", ""),
            subscription_plan=validated_data.get("subscription_plan", Shop.SubscriptionPlan.FREE),
        )
        admin = User.objects.create_user(
            email=validated_data["admin_email"],
            password=validated_data["admin_password"],
            first_name=validated_data["admin_first_name"],
            last_name=validated_data["admin_last_name"],
            role=User.Role.ADMIN,
            shop=shop,
        )
        logger.info("[superadmin] Created shop '%s' (id=%s) with admin %s", shop.name, shop.id, admin.email)
        return {"shop": shop, "admin": admin}


# ─── User ─────────────────────────────────────────────────────────────────────

class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    shop_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name",
            "phone", "avatar", "role", "shop", "shop_name",
            "is_active", "date_joined",
        ]
        read_only_fields = ["id", "role", "shop", "date_joined"]

    def get_full_name(self, obj):
        return obj.get_full_name()

    def get_shop_name(self, obj):
        return obj.shop.name if obj.shop else None


class SellerCreateSerializer(serializers.ModelSerializer):
    """Used by a shop admin to create a new seller (staff) in their shop."""
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "phone", "password"]
        read_only_fields = ["id"]

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def create(self, validated_data):
        shop = self.context["request"].user.shop
        password = validated_data.pop("password")
        seller = User(**validated_data, role=User.Role.SELLER, shop=shop)
        seller.set_password(password)
        seller.save()
        logger.info(
            "[%s] Created seller %s in shop '%s'",
            self.context["request"].user.email,
            seller.email,
            shop.name,
        )
        return seller


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def save(self):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save()
        logger.info("[%s] Changed password", user.email)
        return user


class AdminResetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
