from typing import Annotated

from fastapi import APIRouter, Query

from app.api.v1.deps import CurrentActor, IdempotencyKey
from app.api.v1.endpoints.catalog import ReasonBody
from app.modules.actions import service as actions
from app.modules.reports import service as reports
from app.modules.returns.schemas import ReturnCreate, SaleCancel
from app.modules.sales import service
from app.modules.sales.schemas import RangeQuery, SaleCreate, SaleSearch, SummaryQuery, TopProductsQuery

router = APIRouter()


@router.get("/sales", tags=["sales"])
def search_sales(actor: CurrentActor, q: Annotated[SaleSearch, Query()]):
    return service.search_sales(actor, q)


@router.post("/sales", tags=["sales"], status_code=201)
def create_sale(actor: CurrentActor, body: SaleCreate, key: IdempotencyKey = None):
    return actions.execute_now("record_sale", actor, body, key)


@router.get("/sales/{sale_id}", tags=["sales"])
def get_sale(actor: CurrentActor, sale_id: int):
    return service.get_sale(actor, sale_id)


@router.post("/sales/{sale_id}/cancel", tags=["sales"])
def cancel_sale(actor: CurrentActor, sale_id: int, body: ReasonBody, key: IdempotencyKey = None):
    return actions.execute_now("cancel_sale", actor, SaleCancel(sale_id=sale_id, reason=body.reason), key)


@router.post("/returns", tags=["returns"], status_code=201)
def create_return(actor: CurrentActor, body: ReturnCreate, key: IdempotencyKey = None):
    return actions.execute_now("record_return", actor, body, key)


@router.get("/reports/sales", tags=["reports"])
def sales_report(actor: CurrentActor, q: Annotated[SummaryQuery, Query()]):
    return service.sales_summary(actor, q)


@router.get("/reports/top-products", tags=["reports"])
def top_products(actor: CurrentActor, q: Annotated[TopProductsQuery, Query()]):
    return service.top_products(actor, q)


@router.get("/dashboard", tags=["reports"])
def dashboard(actor: CurrentActor, q: Annotated[RangeQuery, Query()]):
    return reports.dashboard(actor, q)
