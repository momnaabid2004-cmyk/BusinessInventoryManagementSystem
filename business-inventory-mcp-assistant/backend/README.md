# Backend

FastAPI + LangGraph + MCP + SQLAlchemy/SQLite. Setup is in the [root README](../README.md).

Layout: `app/core` (config, security, errors, logging), `app/database` (models, migrations), `app/modules/*`
(business services and repositories), `app/mcp` (server, client, tools), `app/graph` (agent), `app/llm`,
`app/api` (REST), `scripts`, `tests`.

Run the MCP server on its own: `python -m app.mcp.server` (see `docs/mcp-tools.md`).
