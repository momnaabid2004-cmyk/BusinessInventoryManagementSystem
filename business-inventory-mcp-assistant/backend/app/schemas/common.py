"""Shared Pydantic types. The same input models validate REST bodies and MCP tool arguments."""
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PageQuery(Input):
    page: int = Field(1, ge=1, le=100_000)
    page_size: int = Field(20, ge=1, le=100)


Money = Annotated[Decimal, Field(ge=0, le=Decimal("99999999999"), decimal_places=2)]
Quantity = Annotated[int, Field(ge=1, le=1_000_000)]
Id = Annotated[int, Field(ge=1, le=2**62)]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40,
                                       pattern=r"^[A-Za-z0-9][A-Za-z0-9._\-/]*$")]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
Query = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


def page_result(items: list, total: int, page: int, page_size: int) -> dict:
    return {"items": items, "total": total, "page": page, "page_size": page_size}
