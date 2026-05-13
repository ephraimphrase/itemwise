"""
Expenses filters.
"""

import django_filters
from .models import Expense


class ExpenseFilter(django_filters.FilterSet):
    from_date = django_filters.DateFilter(field_name="date", lookup_expr="gte")
    to_date = django_filters.DateFilter(field_name="date", lookup_expr="lte")
    category = django_filters.NumberFilter(field_name="category__id")
    status = django_filters.ChoiceFilter(choices=Expense.Status.choices)
    min_amount = django_filters.NumberFilter(field_name="amount", lookup_expr="gte")
    max_amount = django_filters.NumberFilter(field_name="amount", lookup_expr="lte")

    class Meta:
        model = Expense
        fields = ["category", "status", "from_date", "to_date", "min_amount", "max_amount"]
