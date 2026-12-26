from datetime import date
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import Id, Input, PageQuery, Query, Reason
from app.utils.periods import Period


class InventoryFilter(PageQuery):
    query: Query = ""
    category: Query | None = None
    status: Literal["all", "needs_restock", "low_stock", "out_of_stock", "in_stock"] = Field(
        "all", description="needs_restock = at or below reorder level, including out of stock")


class MovementFilter(PageQuery):
    product_id: Id | None = None
    sku: Query | None = None
    movement_type: Literal["opening", "purchase", "sale", "adjustment", "return", "writeoff",
                           "reversal"] | None = None
    period: Period | None = None
    start_date: date | None = None
    end_date: date | None = None


class StockAdjustment(Input):
    sku: Query = Field(min_length=1, description="Product SKU or barcode")
    quantity_change: int = Field(ge=-1_000_000, le=1_000_000,
                                 description="Positive adds stock, negative removes it")
    kind: Literal["adjustment", "writeoff"] = Field("adjustment", description="writeoff = damaged/expired")
    reason: Reason

    @field_validator("quantity_change")
    @classmethod
    def _nonzero(cls, value):
        if value == 0:
            raise ValueError("quantity_change cannot be zero")
        return value


class MovementReversal(Input):
    movement_id: Id
    reason: Reason
