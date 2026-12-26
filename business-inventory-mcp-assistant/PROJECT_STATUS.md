# Project status

## Features
- [x] Products: search, details, filters, pagination, categories, units, barcode, duplicate checks, deactivate
- [x] Inventory: stock, low/out-of-stock, value at cost, movement ledger, adjustments, write-offs, reversal
- [x] Sales: multi-item, discounts, tax, atomic deduction, backorder policy, history, reports, top products
- [x] Returns (partial, damaged, exact refund) and sale cancellation
- [x] Suppliers, product links, purchase history
- [x] Purchase orders: draft, submit, partial/full receive, cancel, weighted-average cost
- [x] AI assistant: LangGraph loop with 20 business tools, iteration limit, confirmations, persisted context
- [x] MCP server usable by other clients (stdio, streamable HTTP)
- [x] Auth: Argon2, short access tokens, rotating refresh cookie, logout/revocation, roles, user admin
- [x] Security: rate limits, size limit, CORS, audit log, request ids, structured logs
- [x] React UI: all pages, responsive layout, charts, loading/empty/error states
- [x] Alembic migration, seed data, backup script, documentation

## Test status
| Check | Result |
|---|---|
| Backend tests (`pytest`) | 72 passed on Python 3.11 and 3.13 |
| Frontend tests (`vitest`) | 15 passed |
| TypeScript check and production build | passed |
| Browser smoke test (Chromium): all pages, sale, return, receive, adjust, chat confirm, staff view, mobile width | passed with a scripted model |
| Real stdio MCP server | passed |
| Live OpenAI / Gemini conversation | **not run** (no API key) |
| Streamable HTTP transport | one authenticated tool call verified |
| Windows / macOS | not run (built and tested on Linux) |
| Load testing, external security review | not done |
