"""Purchase orders: draft -> ordered -> partially_received -> received (or cancelled)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound, ValidationFailed
from app.core.security import Actor, Perm
from app.database.base import utcnow
from app.database.models import Inventory, ProductSupplier, PurchaseOrder, PurchaseOrderItem, Supplier
from app.database.session import read_session, retry_on_lock, write_session
from app.modules.audit.service import audit
from app.modules.inventory.service import apply_movement
from app.modules.products import repository as products
from app.modules.purchasing.schemas import PurchaseOrderCreate, PurchaseOrderSearch, ReceiveOrder
from app.schemas.common import page_result
from app.utils.money import div_half_up, fmt, to_minor
from app.utils.sql import paginate


def order_view(o: PurchaseOrder) -> dict:
    return {
        "purchase_order_id": o.id, "supplier_id": o.supplier_id, "supplier": o.supplier.name,
        "status": o.status, "notes": o.notes, "created_at": o.created_at.isoformat(),
        "ordered_at": o.ordered_at and o.ordered_at.isoformat(),
        "received_at": o.received_at and o.received_at.isoformat(),
        "total": fmt(sum(i.quantity * i.unit_cost_minor for i in o.items)),
        "items": [{"sku": i.product.sku, "name": i.product.name, "quantity": i.quantity,
                   "received_quantity": i.received_quantity, "unit_cost": fmt(i.unit_cost_minor),
                   "line_total": fmt(i.quantity * i.unit_cost_minor)} for i in o.items],
    }


def _get(db: Session, order_id: int) -> PurchaseOrder:
    order = db.get(PurchaseOrder, order_id)
    if not order:
        raise NotFound(f"Purchase order #{order_id} not found")
    return order


def get_order(actor: Actor, order_id: int) -> dict:
    actor.require(Perm.PURCHASES_READ)
    with read_session() as db:
        return order_view(_get(db, order_id))


def search_orders(actor: Actor, q: PurchaseOrderSearch) -> dict:
    actor.require(Perm.PURCHASES_READ)
    with read_session() as db:
        stmt = select(PurchaseOrder).order_by(PurchaseOrder.id.desc())
        if q.status:
            stmt = stmt.where(PurchaseOrder.status == q.status)
        if q.supplier_id:
            stmt = stmt.where(PurchaseOrder.supplier_id == q.supplier_id)
        rows, total = paginate(db, stmt, q.page, q.page_size)
        return page_result([order_view(o) for (o,) in rows], total, q.page, q.page_size)


@retry_on_lock
def create_order(actor: Actor, data: PurchaseOrderCreate) -> dict:
    """Always creates a draft. Nothing is ordered and stock does not change."""
    actor.require(Perm.PURCHASES_WRITE)
    with write_session() as db:
        supplier = db.get(Supplier, data.supplier_id)
        if not supplier:
            raise NotFound(f"Supplier #{data.supplier_id} not found")
        if not supplier.is_active:
            raise Conflict(f"Supplier {supplier.name} is inactive")
        order = PurchaseOrder(supplier_id=supplier.id, notes=data.notes, created_by=actor.user_id,
                              status="draft")
        seen = set()
        for line in data.items:
            product = products.get_product(db, sku=line.sku)
            if product.id in seen:
                raise ValidationFailed(f"{product.sku} appears twice")
            seen.add(product.id)
            if not product.is_active:
                raise Conflict(f"{product.name} is inactive")
            if line.unit_cost is not None:
                cost = to_minor(line.unit_cost, "unit_cost")
            else:
                link = db.get(ProductSupplier, (product.id, supplier.id))
                cost = (link.supplier_cost_minor if link and link.supplier_cost_minor is not None
                        else product.cost_price_minor)
            order.items.append(PurchaseOrderItem(product_id=product.id, quantity=line.quantity,
                                                 unit_cost_minor=cost, product=product))
        order.supplier = supplier
        db.add(order)
        db.flush()
        audit(db, actor, "purchase_order_drafted", "purchase_order", order.id, {"supplier": supplier.name})
        return order_view(order)


@retry_on_lock
def change_status(actor: Actor, order_id: int, action: str) -> dict:
    """submit: draft -> ordered. cancel: draft/ordered -> cancelled (or close a partial order)."""
    actor.require(Perm.PURCHASES_WRITE)
    allowed = {"submit": ({"draft"}, "ordered"),
               "cancel": ({"draft", "ordered", "partially_received"}, "cancelled")}
    with write_session() as db:
        order = _get(db, order_id)
        sources, target = allowed[action]
        if order.status not in sources:
            raise Conflict(f"Cannot {action} a purchase order that is {order.status}")
        order.status = target
        if action == "submit":
            order.ordered_at = utcnow()
        audit(db, actor, f"purchase_order_{action}", "purchase_order", order.id, {})
        db.flush()
        return order_view(order)


def receive_order(db: Session, actor: Actor, data: ReceiveOrder) -> dict:
    """Add received goods to stock and update the weighted-average cost price."""
    actor.require(Perm.PURCHASES_WRITE)
    order = _get(db, data.purchase_order_id)
    if order.status not in ("ordered", "partially_received"):
        raise Conflict(f"Purchase order #{order.id} is {order.status}; only ordered orders can be received")
    by_sku = {i.product.sku.lower(): i for i in order.items}
    if data.items is None:
        wanted = [(i, i.quantity - i.received_quantity) for i in order.items if i.received_quantity < i.quantity]
    else:
        wanted = []
        for line in data.items:
            item = by_sku.get(line.sku.lower())
            if not item:
                raise ValidationFailed(f"{line.sku} is not on purchase order #{order.id}")
            if any(item is other for other, _ in wanted):
                raise ValidationFailed(f"{line.sku} appears twice")
            wanted.append((item, line.quantity))
    received = []
    for item, quantity in wanted:
        outstanding = item.quantity - item.received_quantity
        if quantity > outstanding:
            raise Conflict(f"Only {outstanding} unit(s) of {item.product.sku} are still outstanding")
        stock = db.get(Inventory, item.product_id)
        on_hand = max(stock.quantity, 0)
        product = item.product
        product.cost_price_minor = div_half_up(
            on_hand * product.cost_price_minor + quantity * item.unit_cost_minor, on_hand + quantity)
        item.received_quantity += quantity
        movement = apply_movement(db, actor, item.product_id, quantity, "purchase",
                                  reason=f"Purchase order #{order.id}", reference_type="purchase_order",
                                  reference_id=order.id)
        received.append({"sku": product.sku, "name": product.name, "quantity": quantity,
                         "stock_after": movement.quantity_after})
    complete = all(i.received_quantity == i.quantity for i in order.items)
    order.status = "received" if complete else "partially_received"
    order.received_at = utcnow()
    db.flush()
    audit(db, actor, "purchase_received", "purchase_order", order.id,
          {"items": [{"sku": r["sku"], "quantity": r["quantity"]} for r in received]})
    return {"purchase_order_id": order.id, "status": order.status, "supplier": order.supplier.name,
            "received": received}
