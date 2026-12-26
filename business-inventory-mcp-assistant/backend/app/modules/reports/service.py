"""Dashboard aggregation: composes the other services so figures always agree with them."""
from app.core.security import Actor, Perm
from app.modules.inventory import service as inventory
from app.modules.inventory.schemas import InventoryFilter, MovementFilter
from app.modules.purchasing import service as purchasing
from app.modules.purchasing.schemas import PurchaseOrderSearch
from app.modules.sales import service as sales
from app.modules.sales.schemas import RangeQuery, SaleSearch, SummaryQuery, TopProductsQuery
from app.modules.settings import service as settings_service
from app.modules.suppliers import service as suppliers


def dashboard(actor: Actor, range_query: RangeQuery) -> dict:
    period = range_query.model_dump(exclude_none=True) or {"period": "last_7_days"}
    data = {
        "settings": settings_service.get_business_settings(actor),
        "inventory": inventory.inventory_summary(actor),
        "today": sales.sales_summary(actor, SummaryQuery(period="today")),
        "period": sales.sales_summary(actor, SummaryQuery(**period)),
        "top_products": sales.top_products(actor, TopProductsQuery(**period))["items"],
        "recent_sales": sales.search_sales(actor, SaleSearch(page_size=8, **period))["items"],
        "recent_movements": inventory.stock_movements(actor, MovementFilter(page_size=8))["items"],
        "restock": inventory.list_inventory(actor, InventoryFilter(status="needs_restock", page_size=8))["items"],
    }
    if actor.can(Perm.PURCHASES_READ):
        data["purchasing"] = {
            "supplier_count": suppliers.search_suppliers(actor, suppliers.SupplierSearch())["total"],
            "orders_by_status": {
                status: purchasing.search_orders(actor, PurchaseOrderSearch(status=status, page_size=1))["total"]
                for status in ("draft", "ordered", "partially_received", "received")},
        }
    return data
