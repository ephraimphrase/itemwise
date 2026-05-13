# ItemWise Backend API Reference

Base URL: `/api/v1/`

## Authentication (`/auth/`)
All protected endpoints require a valid JWT access token passed in the header:
`Authorization: Bearer <your_access_token>`

### 1. Obtain JWT Token
`POST /auth/token/`
- **Payload**: `{"email": "...", "password": "..."}`
- **Response**: `{"access": "...", "refresh": "...", "user": {"id": 1, "role": "admin", "shop_id": 1, "shop_name": "Shop A"}}`

### 2. Refresh JWT Token
`POST /auth/token/refresh/`
- **Payload**: `{"refresh": "..."}`

### 3. Manage Shops (Superadmin Only)
`POST /auth/shops/`
- **Payload**: `{"shop_name": "...", "admin_first_name": "...", "admin_last_name": "...", "admin_email": "...", "admin_password": "..."}`
- **Action**: Creates a new tenant (Shop) and automatically provisions an admin account for it.

### 4. Manage Sellers (Shop Admin Only)
`POST /auth/sellers/`
- **Payload**: `{"first_name": "...", "last_name": "...", "email": "...", "password": "..."}`
- **Action**: Provisions a new seller account. The seller is automatically locked into the admin's shop.

---

## Inventory (`/inventory/`)
Endpoints for managing products, categories, suppliers, and stock levels. Sellers have read-only access to categories and suppliers, but full access to products.

### 1. Categories & Suppliers
- `GET/POST /inventory/categories/`
- `GET/POST /inventory/suppliers/`

### 2. Products
- `GET/POST /inventory/products/`
- `PATCH /inventory/products/{id}/`
- `DELETE /inventory/products/{id}/` (Soft deletes by setting `is_active=False`)

### 3. Stock Management
- **Manual Stock Adjustment**: `POST /inventory/products/{id}/adjust-stock/`
  - **Payload**: `{"adjustment_type": "RESTOCK", "quantity_change": 50, "note": "Received new batch"}`
- **Stock History**: `GET /inventory/products/{id}/stock-history/`
- **Low Stock Alerts**: `GET /inventory/products/low-stock/`

---

## Orders & Returns (`/orders/`)

### 1. Orders
- `GET /orders/` (Sellers see their own, Admins see all)
- `POST /orders/`
  - **Payload**: `{"customer_name": "...", "items": [{"product": 1, "quantity": 2}]}`
  - **Note**: Stock is **not** deducted immediately.
- `PATCH /orders/{id}/update-status/`
  - **Payload**: `{"status": "completed"}`
  - **Note**: Transitioning to `completed` triggers automatic stock deduction and generates an audit log in `StockAdjustment`.

### 2. Returns
- `GET /orders/returns/`
- `POST /orders/returns/`
  - **Payload**: `{"order": 1, "reason": "Defective", "items": [{"order_item": 1, "quantity_returned": 1}]}`
- `PATCH /orders/returns/{id}/process/` (Admin only)
  - **Payload**: `{"status": "approved"}` or `{"status": "refunded", "refund_amount": 50.00}`
  - **Note**: Approving or refunding a return triggers automatic restock of the returned items.

---

## Expenses (`/expenses/`)
Admin-only endpoints for tracking shop expenses.

- `GET/POST /expenses/categories/`
- `GET/POST /expenses/`
- `GET /expenses/summary/`: Returns `grand_total` and a grouped breakdown `by_category`.

---

## Dashboard Analytics (`/dashboard/`)

### 1. Seller Analytics
- `GET /dashboard/seller/summary/`: Personal sales metrics, total orders, and shop-wide low stock count.
- `GET /dashboard/seller/sales-chart/?period=30d`: Time-series data for seller's revenue.

### 2. Admin Analytics
- `GET /dashboard/admin/summary/`: Shop-wide revenue, total orders, total inventory valuation, and pending returns count.
- `GET /dashboard/admin/sales-chart/?period=30d`: Time-series data for shop-wide revenue.
- `GET /dashboard/admin/top-sellers/`: Revenue breakdown grouped by seller.
- `GET /dashboard/admin/alerts/`: Global list of all products below their reorder level.
