from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.deps import CurrentActor, IdempotencyKey
from app.modules.actions import service as actions
from app.modules.inventory import service as inventory
from app.modules.inventory.schemas import InventoryFilter, MovementFilter, MovementReversal, StockAdjustment
from app.modules.products import service as products
from app.modules.products.schemas import (CategoryCreate, ProductCreate, ProductRef, ProductSearch,
                                          ProductUpdate)
from app.schemas.common import PageQuery, Reason
from app.schemas.common import Input

router = APIRouter()


class ReasonBody(Input):
    reason: Reason


@router.get("/products", tags=["products"])
def search_products(actor: CurrentActor, q: Annotated[ProductSearch, Query()]):
    return products.search_products(actor, q)


@router.post("/products", tags=["products"], status_code=201)
def create_product(actor: CurrentActor, body: ProductCreate):
    return products.create_product(actor, body)


@router.get("/products/{product_id}", tags=["products"])
def product_details(actor: CurrentActor, product_id: int):
    return products.product_details(actor, ProductRef(product_id=product_id))


@router.patch("/products/{product_id}", tags=["products"])
def update_product(actor: CurrentActor, product_id: int, body: ProductUpdate):
    return products.update_product(actor, product_id, body)


@router.get("/categories", tags=["products"])
def categories(actor: CurrentActor):
    return products.list_categories(actor)


@router.post("/categories", tags=["products"], status_code=201)
def create_category(actor: CurrentActor, body: CategoryCreate):
    return products.create_category(actor, body)


@router.get("/inventory", tags=["inventory"])
def list_inventory(actor: CurrentActor, q: Annotated[InventoryFilter, Query()]):
    return inventory.list_inventory(actor, q)


@router.get("/inventory/summary", tags=["inventory"])
def summary(actor: CurrentActor):
    return inventory.inventory_summary(actor)


@router.get("/inventory/low-stock", tags=["inventory"])
def low_stock(actor: CurrentActor, q: Annotated[PageQuery, Query()]):
    return inventory.list_inventory(actor, InventoryFilter(status="needs_restock", **q.model_dump()))


@router.get("/inventory/out-of-stock", tags=["inventory"])
def out_of_stock(actor: CurrentActor, q: Annotated[PageQuery, Query()]):
    return inventory.list_inventory(actor, InventoryFilter(status="out_of_stock", **q.model_dump()))


@router.get("/inventory/movements", tags=["inventory"])
def movements(actor: CurrentActor, q: Annotated[MovementFilter, Query()]):
    return inventory.stock_movements(actor, q)


@router.get("/inventory/{product_id}/stock", tags=["inventory"])
def stock(actor: CurrentActor, product_id: int):
    return inventory.check_stock(actor, product_id=product_id)


@router.post("/inventory/adjustments", tags=["inventory"], status_code=201)
def adjust(actor: CurrentActor, body: StockAdjustment, key: IdempotencyKey = None):
    return actions.execute_now("adjust_stock", actor, body, key)


@router.post("/inventory/movements/{movement_id}/reverse", tags=["inventory"], status_code=201)
def reverse(actor: CurrentActor, movement_id: int, body: ReasonBody, key: IdempotencyKey = None):
    data = MovementReversal(movement_id=movement_id, reason=body.reason)
    return actions.execute_now("reverse_movement", actor, data, key)
