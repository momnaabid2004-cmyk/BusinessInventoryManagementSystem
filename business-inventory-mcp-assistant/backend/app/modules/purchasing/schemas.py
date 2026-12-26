from typing import Literal

from pydantic import Field

from app.schemas.common import Id, Input, Money, PageQuery, Quantity, Query


class OrderLine(Input):
    sku: Query = Field(min_length=1)
    quantity: Quantity
    unit_cost: Money | None = Field(None, description="Defaults to the supplier or product cost price")


class PurchaseOrderCreate(Input):
    supplier_id: Id
    items: list[OrderLine] = Field(min_length=1, max_length=100)
    notes: str = Field("", max_length=300)


class PurchaseOrderRef(Input):
    purchase_order_id: Id


class PurchaseOrderSearch(PageQuery):
    status: Literal["draft", "ordered", "partially_received", "received", "cancelled"] | None = None
    supplier_id: Id | None = None


class ReceiveLine(Input):
    sku: Query = Field(min_length=1)
    quantity: Quantity


class ReceiveOrder(Input):
    purchase_order_id: Id
    items: list[ReceiveLine] | None = Field(
        None, min_length=1, max_length=100, description="Omit to receive everything still outstanding")
