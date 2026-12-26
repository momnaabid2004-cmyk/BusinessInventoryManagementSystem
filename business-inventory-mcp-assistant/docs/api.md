# REST API

Base `/api/v1`. Send `Authorization: Bearer <access token>`. Interactive docs at `/docs` (development only).
`/auth/refresh` uses the httpOnly cookie and needs header `X-Requested-With: fetch`.
Direct write endpoints accept `Idempotency-Key` (sales, cancel, returns, adjustments, reversal, receive).
Errors: `{"error": {"code", "message", "request_id", "details?"}}`.
Chat stream events (SSE): `activity`, then `final` (reply, blocks, confirmations) or `error`.

| Method | Path |
|---|---|
| GET | `/health` |
| POST | `/api/v1/auth/login` |
| POST | `/api/v1/auth/refresh` |
| POST | `/api/v1/auth/logout` |
| GET | `/api/v1/auth/me` |
| POST | `/api/v1/auth/change-password` |
| GET | `/api/v1/chat/status` |
| POST | `/api/v1/chat` |
| POST | `/api/v1/chat/stream` |
| GET | `/api/v1/chat/{conversation_id}` |
| GET | `/api/v1/confirmations/{confirmation_id}` |
| POST | `/api/v1/confirmations/{confirmation_id}/confirm` |
| POST | `/api/v1/confirmations/{confirmation_id}/cancel` |
| GET | `/api/v1/products` |
| POST | `/api/v1/products` |
| GET | `/api/v1/products/{product_id}` |
| PATCH | `/api/v1/products/{product_id}` |
| GET | `/api/v1/categories` |
| POST | `/api/v1/categories` |
| GET | `/api/v1/inventory` |
| GET | `/api/v1/inventory/summary` |
| GET | `/api/v1/inventory/low-stock` |
| GET | `/api/v1/inventory/out-of-stock` |
| GET | `/api/v1/inventory/movements` |
| GET | `/api/v1/inventory/{product_id}/stock` |
| POST | `/api/v1/inventory/adjustments` |
| POST | `/api/v1/inventory/movements/{movement_id}/reverse` |
| GET | `/api/v1/sales` |
| POST | `/api/v1/sales` |
| GET | `/api/v1/sales/{sale_id}` |
| POST | `/api/v1/sales/{sale_id}/cancel` |
| POST | `/api/v1/returns` |
| GET | `/api/v1/reports/sales` |
| GET | `/api/v1/reports/top-products` |
| GET | `/api/v1/dashboard` |
| GET | `/api/v1/suppliers` |
| POST | `/api/v1/suppliers` |
| GET | `/api/v1/suppliers/{supplier_id}` |
| PATCH | `/api/v1/suppliers/{supplier_id}` |
| POST | `/api/v1/suppliers/{supplier_id}/products` |
| GET | `/api/v1/purchase-orders` |
| POST | `/api/v1/purchase-orders` |
| GET | `/api/v1/purchase-orders/{purchase_order_id}` |
| POST | `/api/v1/purchase-orders/{purchase_order_id}/submit` |
| POST | `/api/v1/purchase-orders/{purchase_order_id}/cancel` |
| POST | `/api/v1/purchase-orders/{purchase_order_id}/receive` |
| GET | `/api/v1/settings` |
| PUT | `/api/v1/settings` |
| GET | `/api/v1/users` |
| POST | `/api/v1/users` |
| PATCH | `/api/v1/users/{user_id}` |
| GET | `/api/v1/audit-logs` |
