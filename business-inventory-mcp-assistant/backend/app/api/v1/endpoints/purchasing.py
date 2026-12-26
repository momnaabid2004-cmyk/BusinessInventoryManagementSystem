from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.deps import CurrentActor, IdempotencyKey
from app.modules.actions import service as actions
from app.modules.purchasing import service
from app.modules.purchasing.schemas import (PurchaseOrderCreate, PurchaseOrderSearch, ReceiveLine,
                                            ReceiveOrder)
from app.modules.suppliers import service as suppliers
from app.schemas.common import Input

router = APIRouter()


class ReceiveBody(Input):
    items: list[ReceiveLine] | None = None


@router.get("/suppliers", tags=["suppliers"])
def search_suppliers(actor: CurrentActor, q: Annotated[suppliers.SupplierSearch, Query()]):
    return suppliers.search_suppliers(actor, q)


@router.post("/suppliers", tags=["suppliers"], status_code=201)
def create_supplier(actor: CurrentActor, body: suppliers.SupplierCreate):
    return suppliers.create_supplier(actor, body)


@router.get("/suppliers/{supplier_id}", tags=["suppliers"])
def supplier_details(actor: CurrentActor, supplier_id: int):
    return suppliers.supplier_details(actor, supplier_id)


@router.patch("/suppliers/{supplier_id}", tags=["suppliers"])
def update_supplier(actor: CurrentActor, supplier_id: int, body: suppliers.SupplierUpdate):
    return suppliers.update_supplier(actor, supplier_id, body)


@router.post("/suppliers/{supplier_id}/products", tags=["suppliers"])
def link_product(actor: CurrentActor, supplier_id: int, body: suppliers.ProductLink):
    return suppliers.link_product(actor, supplier_id, body)


@router.get("/purchase-orders", tags=["purchasing"])
def search_orders(actor: CurrentActor, q: Annotated[PurchaseOrderSearch, Query()]):
    return service.search_orders(actor, q)


@router.post("/purchase-orders", tags=["purchasing"], status_code=201)
def create_order(actor: CurrentActor, body: PurchaseOrderCreate):
    return service.create_order(actor, body)


@router.get("/purchase-orders/{purchase_order_id}", tags=["purchasing"])
def get_order(actor: CurrentActor, purchase_order_id: int):
    return service.get_order(actor, purchase_order_id)


@router.post("/purchase-orders/{purchase_order_id}/submit", tags=["purchasing"])
def submit_order(actor: CurrentActor, purchase_order_id: int):
    return service.change_status(actor, purchase_order_id, "submit")


@router.post("/purchase-orders/{purchase_order_id}/cancel", tags=["purchasing"])
def cancel_order(actor: CurrentActor, purchase_order_id: int):
    return service.change_status(actor, purchase_order_id, "cancel")


@router.post("/purchase-orders/{purchase_order_id}/receive", tags=["purchasing"])
def receive_order(actor: CurrentActor, purchase_order_id: int, body: ReceiveBody, key: IdempotencyKey = None):
    data = ReceiveOrder(purchase_order_id=purchase_order_id, items=body.items)
    return actions.execute_now("receive_purchase_order", actor, data, key)
