import pytest

from app.core.exceptions import Conflict, Forbidden, InsufficientStock, NotFound, ValidationFailed
from app.database.models import AuditLog, Sale, StockMovement
from app.modules.actions import service as actions
from app.modules.inventory import service as inventory
from app.modules.inventory.schemas import InventoryFilter, MovementReversal, StockAdjustment
from app.modules.products import service as products
from app.modules.products.schemas import ProductCreate, ProductRef, ProductSearch, ProductUpdate
from app.modules.purchasing import service as purchasing
from app.modules.purchasing.schemas import PurchaseOrderCreate, ReceiveOrder
from app.modules.returns.schemas import ReturnCreate, SaleCancel
from app.modules.sales import service as sales
from app.modules.sales.schemas import SaleCreate, SaleSearch, SummaryQuery, TopProductsQuery
from app.modules.settings import service as settings
from tests.conftest import count, stock


def sell(actor, items, discount="0"):
    return actions.execute_now("record_sale", actor, SaleCreate(items=items, discount=discount))


def test_search_details_and_pagination(shop, staff):
    assert products.search_products(staff, ProductSearch(query="juice"))["items"][0]["sku"] == "APPLE"
    assert products.search_products(staff, ProductSearch(query="111"))["total"] == 1
    assert products.search_products(staff, ProductSearch(category="electronics"))["total"] == 1
    assert products.search_products(staff, ProductSearch(query="%"))["total"] == 0  # wildcard is literal
    assert products.search_products(staff, ProductSearch(page_size=1, page=2))["total"] == 2
    detail = products.product_details(staff, ProductRef(sku="apple"))
    assert detail["stock"] == 10 and "cost_price" not in detail
    with pytest.raises(NotFound):
        products.product_details(staff, ProductRef(sku="NOPE"))


@pytest.mark.parametrize("override", [{"sku": "apple"}, {"sku": "NEW", "barcode": "111"}])
def test_duplicate_sku_and_barcode_rejected(shop, admin, override):
    data = {"name": "X", "category": "C", "cost_price": "1", "selling_price": "2"} | override
    with pytest.raises(Conflict):
        products.create_product(admin, ProductCreate(**data))


def test_deactivated_product_keeps_history_but_cannot_be_sold(shop, admin, staff):
    sell(staff, [{"sku": "APPLE", "quantity": 1}])
    products.update_product(admin, shop["apple"], ProductUpdate(is_active=False))
    assert products.search_products(staff, ProductSearch())["total"] == 1
    assert sales.get_sale(staff, 1)["items"][0]["sku"] == "APPLE"
    with pytest.raises(Conflict):
        sell(staff, [{"sku": "APPLE", "quantity": 1}])


def test_low_stock_and_summary(shop, staff, manager):
    low = inventory.list_inventory(manager, InventoryFilter(status="needs_restock"))["items"]
    assert [r["sku"] for r in low] == ["BULB"]
    assert low[0]["suggested_order_quantity"] == 7 and low[0]["preferred_supplier"] == "Acme"
    summary = inventory.inventory_summary(manager)
    assert summary["total_units"] == 13 and summary["stock_value_at_cost"] == "680.00"
    assert "stock_value_at_cost" not in inventory.inventory_summary(staff)


def test_sale_totals_tax_discount_and_stock(shop, admin, staff):
    settings.update_settings(admin, settings.SettingsUpdate(tax_rate_percent="17"))
    sale = sell(staff, [{"sku": "APPLE", "quantity": 3, "discount": "1.50"}, {"sku": "BULB", "quantity": 1}],
                discount="10")
    assert (sale["subtotal"], sale["discount"], sale["tax"], sale["total"]) == (
        "331.50", "11.50", "54.40", "374.40")
    assert (stock("APPLE"), stock("BULB")) == (7, 2)
    assert sum(float(i["line_total"]) for i in sale["items"]) == pytest.approx(374.40)


def test_insufficient_stock_rolls_back_everything(shop, staff):
    movements, audits = count(StockMovement), count(AuditLog)
    with pytest.raises(InsufficientStock):
        sell(staff, [{"sku": "APPLE", "quantity": 2}, {"sku": "BULB", "quantity": 4}])
    assert (stock("APPLE"), stock("BULB")) == (10, 3)
    assert (count(Sale), count(StockMovement), count(AuditLog)) == (0, movements, audits)


def test_backorder_policy(shop, admin, staff):
    settings.update_settings(admin, settings.SettingsUpdate(allow_backorder=True))
    sell(staff, [{"sku": "BULB", "quantity": 5}])
    assert stock("BULB") == -2
    assert inventory.inventory_summary(admin)["total_units"] == 10  # negatives do not reduce value


def test_concurrent_sales_cannot_oversell(shop, staff):
    from concurrent.futures import ThreadPoolExecutor

    def attempt(_):
        try:
            sell(staff, [{"sku": "APPLE", "quantity": 3}])
            return 1
        except InsufficientStock:
            return 0

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(attempt, range(8))) == 3
    assert stock("APPLE") == 1


def test_returns_refund_exactly_and_restock(shop, admin, staff, manager):
    settings.update_settings(admin, settings.SettingsUpdate(tax_rate_percent="7.5"))
    sale = sell(staff, [{"sku": "APPLE", "quantity": 3}], discount="1.00")
    refunds = []
    for restock in (True, True, False):
        result = actions.execute_now("record_return", manager, ReturnCreate(
            sale_id=sale["sale_id"], reason="customer return",
            items=[{"sku": "APPLE", "quantity": 1, "restock": restock}]))
        refunds.append(result["refund"])
    assert sum(round(float(r) * 100) for r in refunds) == round(float(sale["total"]) * 100)
    assert stock("APPLE") == 9  # the damaged unit is not restocked
    assert sales.get_sale(staff, sale["sale_id"])["status"] == "returned"
    summary = sales.sales_summary(manager, SummaryQuery(period="today"))
    assert (summary["revenue"], summary["tax_collected"], summary["transaction_count"]) == ("0.00", "0.00", 0)
    assert summary["cost_of_goods_sold"] == "8.00"
    with pytest.raises(Conflict):
        actions.execute_now("record_return", manager, ReturnCreate(
            sale_id=sale["sale_id"], reason="again", items=[{"sku": "APPLE", "quantity": 1}]))


def test_cancel_sale_restores_stock(shop, staff, manager):
    sale = sell(staff, [{"sku": "APPLE", "quantity": 4}])
    with pytest.raises(Forbidden):
        actions.execute_now("cancel_sale", staff, SaleCancel(sale_id=sale["sale_id"], reason="mistake"))
    actions.execute_now("cancel_sale", manager, SaleCancel(sale_id=sale["sale_id"], reason="mistake"))
    assert stock("APPLE") == 10
    assert sales.get_sale(staff, sale["sale_id"])["status"] == "cancelled"
    assert sales.sales_summary(staff, SummaryQuery(period="today"))["revenue"] == "0.00"


def test_summary_filters_and_top_products(shop, staff, manager):
    from datetime import timedelta
    from sqlalchemy import update
    from app.database.base import utcnow
    from app.database.session import write_session

    old = sell(staff, [{"sku": "APPLE", "quantity": 1}])
    with write_session() as db:
        db.execute(update(Sale).where(Sale.id == old["sale_id"]).values(created_at=utcnow() - timedelta(days=40)))
    sell(staff, [{"sku": "APPLE", "quantity": 5}, {"sku": "BULB", "quantity": 1}])
    today = sales.sales_summary(manager, SummaryQuery(period="today"))
    assert (today["revenue"], today["units_sold"], today["gross_profit"]) == ("352.50", 6, "112.50")
    assert sales.sales_summary(manager, SummaryQuery(period="today", category="electronics"))["revenue"] == "300.00"
    assert sales.sales_summary(manager, SummaryQuery(period="all_time"))["transaction_count"] == 2
    assert sales.search_sales(staff, SaleSearch(period="today", product="bulb"))["total"] == 1
    assert sales.top_products(staff, TopProductsQuery())["items"][0]["sku"] == "APPLE"
    assert sales.top_products(staff, TopProductsQuery(by="revenue"))["items"][0]["sku"] == "BULB"
    assert "gross_profit" not in sales.sales_summary(staff, SummaryQuery(period="today"))


def test_purchase_order_lifecycle(shop, manager):
    order = purchasing.create_order(manager, PurchaseOrderCreate(
        supplier_id=shop["supplier"], items=[{"sku": "BULB", "quantity": 7, "unit_cost": "230"}]))
    oid = order["purchase_order_id"]
    assert order["status"] == "draft" and order["total"] == "1610.00" and stock("BULB") == 3
    receive = lambda qty: actions.execute_now("receive_purchase_order", manager, ReceiveOrder(
        purchase_order_id=oid, items=[{"sku": "BULB", "quantity": qty}]))
    with pytest.raises(Conflict):
        receive(1)  # still a draft
    purchasing.change_status(manager, oid, "submit")
    assert receive(3)["status"] == "partially_received" and stock("BULB") == 6
    with pytest.raises(Conflict):
        receive(5)
    assert receive(4)["status"] == "received" and stock("BULB") == 10
    # weighted average: (3 x 200 + 3 x 230) / 6 = 215, then (6 x 215 + 4 x 230) / 10 = 221
    assert products.product_details(manager, ProductRef(sku="BULB"))["cost_price"] == "221.00"
    with pytest.raises(Conflict):
        receive(1)


def test_failed_multi_line_receipt_rolls_back(shop, manager):
    order = purchasing.create_order(manager, PurchaseOrderCreate(
        supplier_id=shop["supplier"], items=[{"sku": "BULB", "quantity": 2}, {"sku": "APPLE", "quantity": 2}]))
    oid = order["purchase_order_id"]
    purchasing.change_status(manager, oid, "submit")
    with pytest.raises(Conflict):
        actions.execute_now("receive_purchase_order", manager, ReceiveOrder(
            purchase_order_id=oid, items=[{"sku": "BULB", "quantity": 2}, {"sku": "APPLE", "quantity": 3}]))
    assert (stock("BULB"), stock("APPLE")) == (3, 10)
    assert purchasing.get_order(manager, oid)["status"] == "ordered"


def test_adjustment_and_reversal(shop, manager, staff):
    data = StockAdjustment(sku="APPLE", quantity_change=2, kind="writeoff", reason="broken")
    with pytest.raises(Forbidden):
        actions.execute_now("adjust_stock", staff, data)
    result = actions.execute_now("adjust_stock", manager, data)
    assert result["quantity_change"] == -2 and stock("APPLE") == 8
    reversal = MovementReversal(movement_id=result["movement_id"], reason="wrong product")
    actions.execute_now("reverse_movement", manager, reversal)
    assert stock("APPLE") == 10
    with pytest.raises(Conflict):
        actions.execute_now("reverse_movement", manager, reversal)
    with pytest.raises(InsufficientStock):
        actions.execute_now("adjust_stock", manager,
                            StockAdjustment(sku="APPLE", quantity_change=-11, reason="count"))


def test_confirmation_flow(shop, staff, manager):
    proposal = actions.propose(staff, "record_sale", SaleCreate(items=[{"sku": "APPLE", "quantity": 2}]))
    assert proposal["preview"]["total"] == "21.00" and "sale_id" not in proposal["preview"]
    assert stock("APPLE") == 10 and count(Sale) == 0
    cid = proposal["confirmation_id"]
    with pytest.raises(NotFound):
        actions.confirm(manager, cid)  # someone else's request
    first = actions.confirm(staff, cid)
    again = actions.confirm(staff, cid)
    assert first["result"]["sale_id"] == again["result"]["sale_id"]
    assert stock("APPLE") == 8 and count(Sale) == 1


def test_price_change_invalidates_preview(shop, admin, staff):
    cid = actions.propose(staff, "record_sale",
                          SaleCreate(items=[{"sku": "APPLE", "quantity": 1}]))["confirmation_id"]
    products.update_product(admin, shop["apple"], ProductUpdate(selling_price="12"))
    with pytest.raises(Conflict):
        actions.confirm(staff, cid)
    assert stock("APPLE") == 10 and actions.get_action(staff, cid)["status"] == "failed"


def test_cancelled_and_expired_confirmations(shop, staff):
    from datetime import timedelta
    from app.database.base import utcnow
    from app.database.models import PendingAction
    from app.database.session import write_session

    sale = SaleCreate(items=[{"sku": "APPLE", "quantity": 1}])
    cancelled = actions.propose(staff, "record_sale", sale)["confirmation_id"]
    actions.cancel(staff, cancelled)
    expired = actions.propose(staff, "record_sale", sale)["confirmation_id"]
    with write_session() as db:
        db.get(PendingAction, expired).expires_at = utcnow() - timedelta(seconds=1)
    for cid in (cancelled, expired):
        with pytest.raises(Conflict):
            actions.confirm(staff, cid)
    assert stock("APPLE") == 10


def test_idempotency_key(shop, staff):
    data = SaleCreate(items=[{"sku": "APPLE", "quantity": 1}])
    a = actions.execute_now("record_sale", staff, data, "key-12345678")
    b = actions.execute_now("record_sale", staff, data, "key-12345678")
    assert a["sale_id"] == b["sale_id"] and stock("APPLE") == 9
    with pytest.raises(Conflict):
        actions.execute_now("record_sale", staff,
                            SaleCreate(items=[{"sku": "APPLE", "quantity": 2}]), "key-12345678")


def test_sale_validation(shop, staff):
    with pytest.raises(ValidationFailed):
        sell(staff, [{"sku": "APPLE", "quantity": 1, "discount": "11"}])
    with pytest.raises(ValidationFailed):
        sell(staff, [{"sku": "APPLE", "quantity": 1}, {"sku": "111", "quantity": 1}])
    with pytest.raises(ValueError):
        SaleCreate(items=[{"sku": "APPLE", "quantity": -1}])
    with pytest.raises(ValueError):
        SaleCreate(items=[])
