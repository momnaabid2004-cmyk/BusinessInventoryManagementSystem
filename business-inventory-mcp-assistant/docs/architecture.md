# Architecture

```
React (frontend/) ── HTTPS /api/v1 ──> FastAPI (app/api)
                                        │  REST screens call business services directly
                                        └─ /chat ──> LangGraph (app/graph)
                                                      agent ⇄ tools      (limit: MAX_TOOL_ROUNDS)
                                                        │
                                                      MCP client (app/mcp/client.py) ── stdio / streamable HTTP
                                                        │
                                                      MCP server (app/mcp/server.py, app/mcp/tools)
                                                        │  Pydantic validation, permission check
                                                      services (app/modules/*) ──> SQLAlchemy ──> SQLite
```

## Key decisions

- **One rulebook.** REST and MCP use the same services, input models and permission checks.
- **Identity is not a tool argument.** The backend sends a short-lived signed token in MCP `_meta`, so the model
  cannot choose who it is. The token and actor live in a context variable, never in checkpointed graph state.
- **Writes need a human.** Chat write tools run the real operation inside a transaction and roll it back to
  produce an exact preview, stored in `pending_actions`. Confirmation (a REST call from the button) executes it
  once. The assistant's token has `confirm=false`, and it is never offered the `confirm_action` tool.
  A changed price between preview and confirm fails the confirmation.
- **Stock has one door.** `inventory.service.apply_movement` updates quantity with a conditional `UPDATE` and
  writes the ledger row in the same `BEGIN IMMEDIATE` transaction, so concurrent sales cannot oversell.
- **Money** is integer minor units; `Decimal` with half-up rounding. Order discount and tax are allocated to
  lines so parts always add up; partial returns use cumulative rounding so a full return refunds exactly.
- **Conversations** are persisted by LangGraph's SQLite checkpointer, namespaced by user id.

## Failure handling

Errors are `{"error": {code, message, request_id}}`. Logs are JSON lines on stderr with the request id; they do
not contain passwords, tokens or chat text. Database locks are retried three times (whole transaction); only
read-only MCP calls are retried after transport errors; LLM calls have a timeout and two retries. Form writes
accept an `Idempotency-Key`.

## Deviations from the brief

- OpenAI **or** Gemini (the earlier prototype used Gemini).
- The suggested `app/mcp/registry.py` plus `tools/` layout is kept; database models are grouped in five files.
- `cancel_sale` and reversal of stock entries are REST/UI only (not chat tools).
