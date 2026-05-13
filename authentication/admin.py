"""
Authentication admin — rich Django admin for Shop and User.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import Shop, User


class UserInline(admin.TabularInline):
    model = User
    fields = ("email", "first_name", "last_name", "role", "is_active")
    readonly_fields = ("email",)
    extra = 0
    can_delete = False
    show_change_link = True


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "subscription_plan", "subscription_status", "is_active", "member_count", "created_at")
    list_filter = ("subscription_plan", "subscription_status", "is_active")
    search_fields = ("name", "slug", "phone")
    readonly_fields = ("slug", "created_at", "updated_at")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"
    list_per_page = 25
    inlines = [UserInline]

    fieldsets = (
        (_("Shop Info"), {"fields": ("name", "slug", "address", "phone", "logo")}),
        (_("Subscription"), {"fields": ("subscription_plan", "subscription_status", "is_active")}),
        (_("Timestamps"), {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    @admin.display(description="Active Members")
    def member_count(self, obj):
        return obj.members.filter(is_active=True).count()

    actions = ["activate_shops", "suspend_shops"]

    @admin.action(description="Activate selected shops")
    def activate_shops(self, request, queryset):
        updated = queryset.update(subscription_status=Shop.SubscriptionStatus.ACTIVE, is_active=True)
        self.message_user(request, f"{updated} shop(s) activated.")

    @admin.action(description="Suspend selected shops")
    def suspend_shops(self, request, queryset):
        updated = queryset.update(subscription_status=Shop.SubscriptionStatus.SUSPENDED)
        self.message_user(request, f"{updated} shop(s) suspended.")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("email", "get_full_name", "role", "shop", "is_active", "date_joined")
    list_filter = ("role", "is_active", "is_staff", "shop__subscription_plan")
    search_fields = ("email", "first_name", "last_name", "phone")
    ordering = ("-date_joined",)
    date_hierarchy = "date_joined"
    list_per_page = 25
    list_select_related = ("shop",)

    fieldsets = (
        (_("Login"), {"fields": ("email", "password")}),
        (_("Personal Info"), {"fields": ("first_name", "last_name", "phone", "avatar")}),
        (_("Role & Shop"), {"fields": ("role", "shop")}),
        (_("Permissions"), {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions"), "classes": ("collapse",)}),
        (_("Timestamps"), {"fields": ("date_joined", "last_login"), "classes": ("collapse",)}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "first_name", "last_name", "role", "shop", "password1", "password2"),
        }),
    )

    readonly_fields = ("date_joined", "last_login")

    USERNAME_FIELD = "email"

    actions = ["deactivate_users", "activate_users"]

    @admin.action(description="Deactivate selected users")
    def deactivate_users(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} user(s) deactivated.")

    @admin.action(description="Activate selected users")
    def activate_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} user(s) activated.")
