# ItemWise Backend

ItemWise is a multi-tenant Software as a Service (SaaS) backend designed for inventory and order management. It allows multiple independent shops (tenants) to operate on a single database, guaranteeing strict data isolation, role-based access control (RBAC), and automated stock accounting.

## Core Features

- **Multi-Tenant Architecture**: Shared-database, shared-schema tenancy using strict QuerySet scoping. `ShopScopedMixin` automatically filters all records by `request.user.shop`.
- **Role-Based Access Control (RBAC)**:
  - **Platform Superadmin**: Manages shops and provisions shop owners.
  - **Shop Admin**: Owns a specific shop, manages inventory, sellers, expenses, and views global shop analytics.
  - **Seller**: Staff members who process sales and view personal performance analytics.
- **Automated Inventory Tracking**:
  - Stock is automatically deducted when an order is marked `completed`.
  - Stock is automatically replenished when a return is `approved` or `refunded`.
  - Full audit trail recorded in `StockAdjustment` for every stock change (manual or automated).
- **Robust Security**: Custom JWT claims injecting the user's tenant ID, ensuring that data leaking across tenants is impossible.
- **Production Grade Performance**: Database-level aggregation using `F()` expressions and `TruncDate` for dashboard analytics. Bulk inserts are utilized for high-volume transactions like order items.

## Tech Stack
- **Framework**: Django 5.2, Django REST Framework (DRF)
- **Authentication**: SimpleJWT
- **Database**: SQLite (Development) / PostgreSQL (Production ready)
- **Documentation**: drf-spectacular (OpenAPI 3)

## Project Structure

- `authentication/`: Handles multi-tenant `Shop` model, custom `User` model, JWT claims, and seller provisioning.
- `inventory/`: Models and endpoints for `Category`, `Supplier`, `Product`, and immutable `StockAdjustment` logs.
- `expenses/`: Tracks operational costs and groups them by `ExpenseCategory`.
- `orders/`: Manages `Order` processing, `OrderItem` tracking, and `Return` workflows. Includes signals for auto-stock updates.
- `dashboard/`: Highly optimized endpoints serving aggregated analytics for charts and summaries.
- `core/`: Global utilities, custom RBAC permissions, and multi-tenant scoping mixins.

## Local Setup

1. **Clone & Environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Database Setup**
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

3. **Create Platform Superadmin**
   ```bash
   python manage.py createsuperuser
   ```

4. **Run Server**
   ```bash
   python manage.py runserver
   ```

## Testing

The project is fully unit-tested using Django's built-in `APITestCase`. The tests cover RBAC isolation, automated stock deduction signals, JWT generation, and endpoint validation.

Run the test suite:
```bash
python manage.py test
```

## Documentation

Once the server is running, you can access the interactive OpenAPI documentation:
- **Swagger UI**: `http://localhost:8000/api/schema/swagger-ui/`
- **Redoc**: `http://localhost:8000/api/schema/redoc/`

For a detailed breakdown of all endpoints, refer to the [API Reference](API_REFERENCE.md).
