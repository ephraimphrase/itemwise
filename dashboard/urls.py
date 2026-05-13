"""
Dashboard URL configuration.
"""

from django.urls import path
from .views import (
    SellerDashboardSummaryView,
    SellerSalesChartView,
    AdminDashboardSummaryView,
    AdminSalesChartView,
    AdminTopSellersView,
    AdminAlertsView,
)

urlpatterns = [
    # Seller dashboard
    path("seller/summary/", SellerDashboardSummaryView.as_view(), name="seller-dashboard-summary"),
    path("seller/sales-chart/", SellerSalesChartView.as_view(), name="seller-sales-chart"),

    # Shop admin dashboard
    path("admin/summary/", AdminDashboardSummaryView.as_view(), name="admin-dashboard-summary"),
    path("admin/sales-chart/", AdminSalesChartView.as_view(), name="admin-sales-chart"),
    path("admin/top-sellers/", AdminTopSellersView.as_view(), name="admin-top-sellers"),
    path("admin/alerts/", AdminAlertsView.as_view(), name="admin-alerts"),
]
