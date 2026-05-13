"""
Custom DRF pagination — consistent response envelope across all list endpoints.
"""

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "total_pages": self.page.paginator.num_pages,
                "current_page": self.page.number,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "results": data,
            }
        )

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "required": ["count", "results"],
            "properties": {
                "count":        {"type": "integer", "example": 42},
                "total_pages":  {"type": "integer", "example": 3},
                "current_page": {"type": "integer", "example": 1},
                "next":         {"type": "string", "nullable": True},
                "previous":     {"type": "string", "nullable": True},
                "results":      schema,
            },
        }
