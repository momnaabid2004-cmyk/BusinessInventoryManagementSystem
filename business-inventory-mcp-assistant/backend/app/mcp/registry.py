"""Tool registry: name, input schema, permission and handler for every MCP tool.
Handlers only translate arguments; business rules live in app.modules."""
from dataclasses import dataclass
from typing import Callable

from pydantic import BaseModel

from app.core.security import Actor, Perm


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_model: type[BaseModel]
    handler: Callable[[Actor, BaseModel], dict | list]
    permission: Perm
    activity: str                  # friendly label shown in the UI
    kind: str = "read"             # read | draft | confirm (previews only) | commit

    def input_schema(self) -> dict:
        return self.input_model.model_json_schema()


TOOLS: dict[str, ToolSpec] = {}


def register(spec: ToolSpec) -> None:
    if spec.name in TOOLS:
        raise ValueError(f"Duplicate tool name: {spec.name}")
    TOOLS[spec.name] = spec


def load_tools() -> dict[str, ToolSpec]:
    from app.mcp import tools  # noqa: F401  (importing registers every tool)
    return TOOLS
