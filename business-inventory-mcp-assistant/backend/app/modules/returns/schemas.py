from pydantic import Field

from app.schemas.common import Id, Input, Quantity, Query, Reason


class ReturnLine(Input):
    sku: Query = Field(min_length=1)
    quantity: Quantity
    restock: bool = Field(True, description="false if the goods are damaged/expired and not resellable")


class ReturnCreate(Input):
    sale_id: Id
    items: list[ReturnLine] = Field(min_length=1, max_length=50)
    reason: Reason


class SaleCancel(Input):
    sale_id: Id
    reason: Reason
