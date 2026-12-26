# MCP tools

Server: `python -m app.mcp.server` (from `backend/`, official Python MCP SDK).
Transport: `MCP_TRANSPORT=stdio` (default) or `streamable-http` (binds 127.0.0.1; put TLS in front if remote).

Results: `{"ok": true, "data": ...}` or `{"ok": false, "error": {"code", "message"}}`.

## Identity and permissions
- Backend: signed short-lived token in request `_meta.actor_token`.
- Other stdio clients: set `MCP_ACTOR=<username>` in the server's environment; without it the client is
  read-only with staff permissions. HTTP clients must send a token.
- `confirm_action` works only for callers allowed to confirm (`MCP_ALLOW_CONFIRM=true` for a standalone client
  that asks a human first). The built-in assistant never gets it.

Example client configuration:

```json
{"mcpServers": {"shop": {"command": "/path/to/backend/.venv/bin/python", "args": ["-m", "app.mcp.server"],
  "cwd": "/path/to/backend", "env": {"MCP_ACTOR": "manager"}}}}
```

If your client ignores `cwd`, set `PYTHONPATH` to the `backend` folder in `env`.

## Tools
`read` = no change; `draft` = creates a draft; `confirm` = preview only; `commit` = executes a preview.

| Tool | Kind | Permission | Arguments | Description |
|---|---|---|---|---|
| `confirm_action` | commit | products:read | confirmation_id | Execute a previewed action AFTER the human user has explicitly approved it. |
| `check_stock` | read | inventory:read | product_id, sku | Current stock quantity of one product (by product_id or SKU/barcode). |
| `get_inventory_summary` | read | inventory:read | — | Totals: products, units, low/out-of-stock counts, per-category breakdown and (managers) stock value at cost. |
| `get_low_stock_products` | read | inventory:read | page, page_size, category | Products needing restock (at or below reorder level, including out of stock). For managers also returns preferred_supplier_id, quantity_on_order and suggested_order_quantity. |
| `get_out_of_stock_products` | read | inventory:read | page, page_size, category | Products with no stock left. |
| `get_stock_movements` | read | inventory:read | page, page_size, product_id, sku, movement_type, period, start_date, end_date | Stock ledger history, newest first, filterable by product, type and date. |
| `adjust_stock` | confirm | inventory:write | sku, quantity_change, kind, reason | PREVIEW a manual stock adjustment or damaged/expired write-off. Nothing changes until the user confirms. A reason is required. |
| `search_products` | read | products:read | page, page_size, query, category, active | Search products by name, SKU, barcode, category or keyword. Returns price and stock. Paginated. |
| `get_product_details` | read | products:read | product_id, sku | Full details of one product (by product_id or SKU/barcode), including its suppliers if permitted. |
| `list_categories` | read | products:read | — | All product categories with product counts. |
| `search_suppliers` | read | suppliers:read | page, page_size, query | Find suppliers by name, contact, phone or email. |
| `get_supplier_details` | read | suppliers:read | supplier_id | Supplier contact details, supplied products and purchase history. |
| `create_purchase_order` | draft | purchases:write | supplier_id, items, notes | Create a DRAFT purchase order for one supplier. It is not sent and stock does not change; the user reviews and submits it on the Purchase Orders page. |
| `get_purchase_order` | read | purchases:read | purchase_order_id | Status and items of one purchase order. |
| `receive_purchase_order` | confirm | purchases:write | purchase_order_id, items | PREVIEW receiving goods for an ordered purchase order (all outstanding items, or a partial list). Stock changes only after the user confirms. |
| `record_sale` | confirm | sales:create | items, discount, notes | PREVIEW a sale with one or more items (prices, tax and stock are validated). Nothing is recorded until the user presses Confirm. |
| `get_sale_details` | read | sales:read | sale_id | One sale with its items and returns. |
| `search_sales` | read | sales:read | period, start_date, end_date, page, page_size, product | Sales history filtered by date range (default last 30 days) and product. |
| `generate_sales_summary` | read | sales:read | period, start_date, end_date, category | Revenue, transactions, units, average order value and (managers) cost and gross profit for a date range, optionally for one category. Default range: last 7 days. |
| `get_top_selling_products` | read | sales:read | period, start_date, end_date, category, limit, by | Best sellers by units or revenue for a date range (default this month). |
| `record_return` | confirm | returns:write | sale_id, items, reason | PREVIEW a customer return for items of a sale. restock=false for damaged goods. Nothing changes until the user confirms. A reason is required. |
