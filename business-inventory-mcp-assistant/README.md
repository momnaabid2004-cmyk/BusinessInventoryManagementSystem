# Business Inventory & Sales MCP Assistant

Inventory, sales, supplier and purchasing management for a small retail shop, with an AI assistant.

`React + TypeScript → FastAPI → LangGraph → MCP client → MCP server → services → SQLite`

## Quick start

Needs Python 3.11+ and Node.js 20.19+ (or 22.12+).

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env                 # Windows: copy .env.example .env
python scripts/seed_db.py            # creates the schema and demo data
python -m uvicorn app.main:app --port 8000
```

API docs (Swagger): http://127.0.0.1:8000/docs

The MCP server is started by the backend automatically (stdio). You do not need to start it yourself.

### 2. Frontend (second terminal)

```bash
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

### 3. AI chat (optional)

Put **one** of `OPENAI_API_KEY` or `GEMINI_API_KEY` in `backend/.env` and restart the backend.
Without a key every other screen works and the chat page says it is not configured.

## Demo logins

| User | Password | Can do |
|---|---|---|
| admin | `Admin-Demo-123` | Everything, including users, settings, products and suppliers |
| manager | `Manager-Demo-123` | Inventory, sales, returns, purchasing, reports |
| staff | `Staff-Demo-123` | Search products, check stock, make and view sales, see revenue totals (not cost, profit or stock value) |

**Change these** on *Settings → Change my password* (an admin can also reset any user's password there), or set
`SEED_*_PASSWORD` in `.env` before seeding. Production mode refuses to seed with demo passwords.

## Using the assistant

Try: "Show products that need restocking", "What were our sales last week?", "Top five products this month",
"Create draft purchase orders for low stock", "Sell 2 of SKU-100".

Sales, returns, stock adjustments and goods receipts asked for in chat are only **previewed**. They happen when
you press **Confirm** on the card. Purchase orders are created as drafts.

## Tests

```bash
cd backend && python -m pytest       # unit, MCP, LangGraph and API tests (no API key needed)
cd frontend && npm test && npm run build
```

## End-to-end smoke test (manual, about 5 minutes)

1. Seed an empty database and start both servers.
2. Sign in as `admin`; the Overview shows 11 products and recent sales.
3. *Sales → New sale*: sell 2 × Bath Soap. Check the stock dropped on *Inventory*.
4. Open that sale → *Return items* (1 unit). Check *Stock movements* shows `sale` and `return`.
5. *Purchase orders*: submit the draft, then *Receive*. Stock increases.
6. With an API key: in *Assistant* ask "Sell 2 of SKU-100", check the card, press **Confirm**.
7. Sign in as `staff`: no Suppliers/Reports pages and no inventory value.

## Backup and restore

```bash
cd backend && python scripts/backup_db.py /path/to/backups     # safe while running; verifies integrity
```

To restore: stop the backend, copy a backup over `data/shop.db`, delete any `shop.db-wal` / `shop.db-shm`, start.

## Production notes

- Set `APP_ENV=production`, a 32+ character `JWT_SECRET`, `COOKIE_SECURE=true` and real seed passwords.
- Run `npm run build` and serve `frontend/dist` from a web server that also proxies `/api` to the backend on the
  **same HTTPS origin** (simplest and safest for the session cookie). Route unknown paths to `index.html`.
- Run **one** backend process (`uvicorn` without `--workers`): rate limits and conversation locks are in memory.
- Upgrades: back up, then `python scripts/init_db.py` (Alembic migrations).
- Disable proxy buffering for `/api/v1/chat/stream`.

## Known limitations

- **Live OpenAI/Gemini calls have not been tested** (no API key was available while building). The agent loop,
  MCP tools and confirmation flow are tested with a scripted model; check real answers after adding your key.
- SQLite suits one shop and one server instance. High concurrency would call for PostgreSQL.
- Money assumes currencies with 2 decimal places. One tax rate applies to the whole sale (tax-exclusive prices).
- No barcode scanner, printing/receipts, CSV export, multiple branches or password-reset email.
- Product pickers in the sale/order forms list the first 100 active products.
- Rate limiting is per process and per client IP for login; behind a proxy all users share one IP unless you run
  uvicorn with `--proxy-headers --forwarded-allow-ips`.
- Expired sessions, confirmations and idempotency keys are not purged automatically.
- Reports attribute returns to the date of the original sale.
- Confirm cards and result tables are not restored after leaving the chat page (the text history is). An
  unconfirmed request changes nothing; just ask again.

See `docs/` for architecture, database, MCP tools and API, and `PROJECT_STATUS.md` for the checklist.

---

### Roman Urdu mein mukhtasar

1. `backend` mein: venv banao, `pip install -r requirements-dev.txt`, `.env.example` ko `.env` banao,
   `python scripts/seed_db.py`, phir `python -m uvicorn app.main:app`.
2. `frontend` mein: `npm install`, phir `npm run dev` aur browser mein http://localhost:5173 kholo.
3. Login: `admin` / `Admin-Demo-123`.
4. AI chat ke liye `.env` mein `GEMINI_API_KEY` (ya `OPENAI_API_KEY`) daalo.
