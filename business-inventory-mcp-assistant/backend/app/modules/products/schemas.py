from typing import Literal

from pydantic import Field

from app.schemas.common import Id, Input, Money, PageQuery, Query, Sku

Unit = Literal["piece", "kg", "g", "litre", "ml", "pack", "box", "dozen", "metre"]


class ProductSearch(PageQuery):
    query: Query = Field("", description="Name, SKU, barcode, category or keyword")
    category: Query | None = Field(None, description="Exact category name")
    active: Literal["active", "inactive", "all"] = "active"


class ProductRef(Input):
    """Identify one product by id, SKU or barcode."""
    product_id: Id | None = None
    sku: Query | None = Field(None, description="Product SKU or barcode")


class ProductCreate(Input):
    name: str = Field(min_length=1, max_length=160)
    sku: Sku
    barcode: str | None = Field(None, max_length=40, pattern=r"^[A-Za-z0-9\-]*$")
    description: str = Field("", max_length=1000)
    category: str = Field(min_length=1, max_length=80)
    unit: Unit = "piece"
    cost_price: Money
    selling_price: Money
    reorder_level: int = Field(0, ge=0, le=1_000_000)
    opening_stock: int = Field(0, ge=0, le=1_000_000)


class ProductUpdate(Input):
    name: str | None = Field(None, min_length=1, max_length=160)
    sku: Sku | None = None
    barcode: str | None = Field(None, max_length=40, pattern=r"^[A-Za-z0-9\-]*$")
    description: str | None = Field(None, max_length=1000)
    category: str | None = Field(None, min_length=1, max_length=80)
    unit: Unit | None = None
    cost_price: Money | None = None
    selling_price: Money | None = None
    reorder_level: int | None = Field(None, ge=0, le=1_000_000)
    is_active: bool | None = None


class CategoryCreate(Input):
    name: str = Field(min_length=1, max_length=80)
