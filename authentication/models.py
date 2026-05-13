"""
Authentication models: Shop (tenant) and User.
"""

from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .managers import UserManager


class Shop(models.Model):
    """
    The core tenant unit. Every shop is an independent business
    subscribing to the ItemWise platform.
    """

    class SubscriptionPlan(models.TextChoices):
        FREE = "free", _("Free")
        BASIC = "basic", _("Basic")
        PRO = "pro", _("Pro")

    class SubscriptionStatus(models.TextChoices):
        ACTIVE = "active", _("Active")
        INACTIVE = "inactive", _("Inactive")
        SUSPENDED = "suspended", _("Suspended")

    name = models.CharField(_("shop name"), max_length=200)
    slug = models.SlugField(_("slug"), unique=True, max_length=220)
    address = models.TextField(_("address"), blank=True)
    phone = models.CharField(_("phone"), max_length=20, blank=True)
    logo = models.ImageField(_("logo"), upload_to="shops/logos/", blank=True, null=True)
    subscription_plan = models.CharField(
        _("subscription plan"),
        max_length=10,
        choices=SubscriptionPlan.choices,
        default=SubscriptionPlan.FREE,
    )
    subscription_status = models.CharField(
        _("subscription status"),
        max_length=10,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.ACTIVE,
    )
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = _("shop")
        verbose_name_plural = _("shops")
        indexes = [models.Index(fields=["slug"])]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Shop.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def is_subscription_active(self):
        return self.subscription_status == self.SubscriptionStatus.ACTIVE


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom user model — email is the login identifier.

    Role hierarchy:
      superadmin  → Platform owner (no shop affiliation, is_superuser=True)
      admin       → Shop owner / manager
      seller      → Shop staff / employee
    """

    class Role(models.TextChoices):
        SUPERADMIN = "superadmin", _("Platform Superadmin")
        ADMIN = "admin", _("Shop Admin")
        SELLER = "seller", _("Seller")

    email = models.EmailField(_("email address"), unique=True)
    first_name = models.CharField(_("first name"), max_length=150)
    last_name = models.CharField(_("last name"), max_length=150)
    phone = models.CharField(_("phone"), max_length=20, blank=True)
    avatar = models.ImageField(_("avatar"), upload_to="avatars/", blank=True, null=True)
    role = models.CharField(
        _("role"),
        max_length=12,
        choices=Role.choices,
        default=Role.SELLER,
        db_index=True,
    )
    shop = models.ForeignKey(
        Shop,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
        verbose_name=_("shop"),
    )
    is_active = models.BooleanField(_("active"), default=True)
    is_staff = models.BooleanField(_("staff status"), default=False)
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        ordering = ["first_name", "last_name"]
        verbose_name = _("user")
        verbose_name_plural = _("users")
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["shop", "role"]),
        ]

    def __str__(self):
        return f"{self.get_full_name()} <{self.email}>"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name

    @property
    def is_shop_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_seller(self):
        return self.role == self.Role.SELLER

    def clean(self):
        from django.core.exceptions import ValidationError
        # Superadmins must not be linked to a shop
        if self.is_superuser and self.shop_id:
            raise ValidationError("Platform superadmins cannot belong to a shop.")
        # Admin and seller must have a shop
        if self.role in (self.Role.ADMIN, self.Role.SELLER) and not self.shop_id:
            raise ValidationError(f"A user with role '{self.role}' must belong to a shop.")
