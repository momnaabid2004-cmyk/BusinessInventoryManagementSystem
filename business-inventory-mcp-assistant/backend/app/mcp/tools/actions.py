"""Confirmation tool for external MCP clients that have a human in the loop. The built-in assistant is
never given this tool, and the server refuses it unless the caller is allowed to confirm."""
from pydantic import Field

from app.core.security import Perm
from app.mcp.registry import ToolSpec, register
from app.modules.actions.service import confirm
from app.schemas.common import Input


class ConfirmAction(Input):
    confirmation_id: str = Field(min_length=32, max_length=32, pattern="^[0-9a-f]+$")


register(ToolSpec(
    "confirm_action",
    "Execute a previewed action AFTER the human user has explicitly approved it.",
    ConfirmAction, lambda a, q: confirm(a, q.confirmation_id), Perm.PRODUCTS_READ, "Confirming", kind="commit"))
