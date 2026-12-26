from datetime import date
from decimal import Decimal

from pydantic import Field

from app.schemas.common import Id, Input, Money, PageQuery, Quantity, Query
from app.utils.periods import Period


class SaleLine(Input):
    sku: Query = Field(min_length=1, description="Product SKU or barcode")
    quantity: Quantity
    discount: Money = Field(Decimal(0), description="Discount amount for this line, in currency units")


class SaleCreate(Input):
    items: list[SaleLine] = Field(min_length=1, max_length=50)
    discount: Money = Field(Decimal(0), description="Discount amount on the whole sale")
    notes: str = Field("", max_length=300)


class RangeQuery(Input):
    period: Period | None = Field(None, description="Named range in the business timezone")
    start_date: date | None = Field(None, description="YYYY-MM-DD, with end_date for a custom range")
    end_date: date | None = None


class SaleSearch(PageQuery, RangeQuery):
    product: Query | None = Field(None, description="Only sales containing this product name or SKU")


class SummaryQuery(RangeQuery):
    category: Query | None = Field(None, description="Restrict to one product category")


class TopProductsQuery(SummaryQuery):
    limit: int = Field(5, ge=1, le=50)
    by: str = Field("units", pattern="^(units|revenue)$")


class SaleRef(Input):
    sale_id: Id
