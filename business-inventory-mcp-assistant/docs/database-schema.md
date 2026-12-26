# Database schema

SQLite, foreign keys enforced on every connection, WAL mode, timestamps in UTC. Money columns end in `_minor`.
Schema source: `app/database/models/`; migration: `app/database/migrations/versions/0001_initial_schema.py`.

| Table | Purpose and main constraints |
|---|---|
| users | username unique, Argon2 hash, role admin/manager/staff, is_active |
| refresh_sessions | login sessions; hashed rotating refresh token, expiry, revocation |
| categories | name unique (case-insensitive) |
| products | sku unique (case-insensitive), barcode unique, prices ≥ 0, reorder_level ≥ 0, is_active (soft delete) |
| inventory | one row per product; quantity (negative only if backorder is enabled) |
| stock_movements | append-only ledger: type, change ≠ 0, quantity_after, reference, reverses_movement_id unique |
| sales | status, subtotal, discount, tax, total, tax rate used |
| sale_items | price and cost snapshots, discount, net, tax; 0 ≤ returned ≤ quantity |
| returns, return_items | refunds (net and tax), whether restocked, reason |
| suppliers, product_suppliers | contacts; preferred supplier and supplier cost per product |
| purchase_orders, purchase_order_items | status flow; 0 ≤ received ≤ quantity |
| pending_actions | previewed writes awaiting confirmation |
| idempotency_keys | (user, key) → stored response |
| audit_logs | who did what, with request id |
| settings | business name, currency, timezone, tax rate, backorder policy |

Cost price is a **weighted average**, updated when purchased goods are received. Past sales keep the cost
they had when sold.
