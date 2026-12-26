"""Stock rules. apply_movement is the only code path that changes inventory quantities."""
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, InsufficientStock, NotFound
from app.core.security import Actor, Perm
from app.database.models import Inventory, Product, ProductSupplier, StockMovement, User
from app.database.session import read_session
from app.modules.audit.service import audit
from app.modules.inventory import repository
from app.modules.inventory.schemas import InventoryFilter, MovementFilter, MovementReversal, StockAdjustment
from app.modules.products import repository as products
from app.modules.settings import service as settings_service
from app.schemas.common import page_result
from app.utils.money import fmt
from app.utils.periods import resolve_range
from app.utils.sql import paginate


def apply_movement(db: Session, actor: Actor, product_id: int, change: int, movement_type: str, *,
                   reason: str = "", reference_type: str | None = None, reference_id: int | None = None,
                   reverses: int | None = None, allow_negative: bool = False) -> StockMovement:
    """Change stock and write the ledger entry in the caller's transaction."""
    stmt = update(Inventory).where(Inventory.product_id == product_id)
    if change < 0 and not allow_negative:
        stmt = stmt.where(Inventory.quantity + change >= 0)  # atomic guard against overselling
    result = db.execute(stmt.values(quantity=Inventory.quantity + change)
                        .execution_options(synchronize_session=False))
    stock = db.get(Inventory, product_id)
    if stock is None:
        raise NotFound("Inventory record not found")
    db.refresh(stock)
    if result.rowcount != 1:
        product = db.get(Product, product_id)
        raise InsufficientStock(
            f"Insufficient stock for {product.name} ({product.sku}): {stock.quantity} available, "
            f"{-change} requested", details={"sku": product.sku, "available": stock.quantity})
    movement = StockMovement(
        product_id=product_id, movement_type=movement_type, quantity_change=change,
        quantity_after=stock.quantity, reason=reason, reference_type=reference_type,
        reference_id=reference_id, reverses_movement_id=reverses, user_id=actor.user_id)
    db.add(movement)
    db.flush()
    return movement


def adjust_stock(db: Session, actor: Actor, data: StockAdjustment) -> dict:
    actor.require(Perm.INVENTORY_WRITE)
    product = products.get_product(db, sku=data.sku)
    change = data.quantity_change
    if data.kind == "writeoff" and change > 0:
        change = -change
    movement = apply_movement(db, actor, product.id, change, data.kind, reason=data.reason)
    audit(db, actor, f"stock_{data.kind}", "stock_movement", movement.id,
          {"sku": product.sku, "change": change, "reason": data.reason})
    return {"movement_id": movement.id, "sku": product.sku, "name": product.name, "quantity_change": change,
            "stock_after": movement.quantity_after, "kind": data.kind, "reason": data.reason}


def reverse_movement(db: Session, actor: Actor, data: MovementReversal) -> dict:
    """Undo a mistaken manual entry by posting the opposite entry (history is never edited).
    Sales are reversed with cancel/return; purchase receipts stay linked to their order."""
    actor.require(Perm.INVENTORY_WRITE)
    original = db.get(StockMovement, data.movement_id)
    if not original:
        raise NotFound("Stock movement not found")
    if original.movement_type not in ("adjustment", "writeoff", "opening"):
        raise Conflict("Only manual adjustments, write-offs and opening stock can be reversed here")
    if db.scalar(select(StockMovement.id).where(StockMovement.reverses_movement_id == original.id)):
        raise Conflict("This movement has already been reversed")
    movement = apply_movement(db, actor, original.product_id, -original.quantity_change, "reversal",
                              reason=data.reason, reference_type="stock_movement",
                              reference_id=original.id, reverses=original.id)
    audit(db, actor, "stock_reversal", "stock_movement", movement.id,
          {"reverses": original.id, "reason": data.reason})
    return {"movement_id": movement.id, "reverses_movement_id": original.id,
            "sku": original.product.sku, "quantity_change": movement.quantity_change,
            "stock_after": movement.quantity_after}


def _stock_row(actor: Actor, p: Product, preferred: dict, on_order: dict) -> dict:
    from app.modules.products.service import product_view  # avoids an import cycle

    row = product_view(actor, p)
    quantity = row["stock"]
    if actor.can(Perm.REPORTS_READ):
        row["stock_value_at_cost"] = fmt(max(quantity, 0) * p.cost_price_minor)
    if actor.can(Perm.PURCHASES_READ):
        incoming = on_order.get(p.id, 0)
        link = preferred.get(p.id)
        # Target stock is twice the reorder level (at least 1), less what is already on order.
        target = max(p.reorder_level * 2, 1)
        needs = quantity <= p.reorder_level
        row |= {
            "quantity_on_order": incoming,
            "suggested_order_quantity": max(target - quantity - incoming, 0) if needs else 0,
            "preferred_supplier_id": link.supplier_id if link else None,
            "preferred_supplier": link.supplier.name if link else None,
        }
    return row


def list_inventory(actor: Actor, q: InventoryFilter) -> dict:
    actor.require(Perm.INVENTORY_READ)
    with read_session() as db:
        stmt = repository.inventory_stmt(q.query, q.category, q.status)
        rows, total = paginate(db, stmt, q.page, q.page_size)
        ids = [p.id for (p,) in rows]
        links = db.scalars(select(ProductSupplier).where(ProductSupplier.product_id.in_(ids))
                           .order_by(ProductSupplier.is_preferred))
        preferred = {link.product_id: link for link in links}  # preferred one wins
        on_order = repository.quantities_on_order(db)
        items = [_stock_row(actor, p, preferred, on_order) for (p,) in rows]
        return page_result(items, total, q.page, q.page_size)


def check_stock(actor: Actor, product_id: int | None = None, sku: str | None = None) -> dict:
    actor.require(Perm.INVENTORY_READ)
    with read_session() as db:
        p = products.get_product(db, product_id, sku)
        quantity = p.inventory.quantity
        from app.modules.products.service import stock_status

        return {"product_id": p.id, "sku": p.sku, "name": p.name, "stock": quantity, "unit": p.unit,
                "reorder_level": p.reorder_level, "stock_status": stock_status(quantity, p.reorder_level),
                "is_active": p.is_active}


def inventory_summary(actor: Actor) -> dict:
    actor.require(Perm.INVENTORY_READ)
    with read_session() as db:
        units, cost_value, retail_value = repository.totals(db)
        data = {
            "total_products": repository.count(db),
            "total_units": units,
            "low_stock_count": repository.count(db, repository.NEEDS_RESTOCK),
            "out_of_stock_count": repository.count(db, Inventory.quantity <= 0),
            "note": "low_stock_count includes out-of-stock products (at or below reorder level).",
        }
        categories = repository.by_category(db)
        data["categories"] = [{"category": n, "products": c, "units": u} for n, c, u, _ in categories]
        if actor.can(Perm.REPORTS_READ):
            data["currency"] = settings_service.load(db)["currency"]
            data["stock_value_at_cost"] = fmt(cost_value)
            data["stock_value_at_selling_price"] = fmt(retail_value)
            for row, (*_, value) in zip(data["categories"], categories):
                row["stock_value_at_cost"] = fmt(value)
        return data


def stock_movements(actor: Actor, q: MovementFilter) -> dict:
    actor.require(Perm.INVENTORY_READ)
    with read_session() as db:
        stmt = (select(StockMovement, User.username).join(User, User.id == StockMovement.user_id)
                .order_by(StockMovement.id.desc()))
        if q.product_id or q.sku:
            stmt = stmt.where(StockMovement.product_id == products.get_product(db, q.product_id, q.sku).id)
        if q.movement_type:
            stmt = stmt.where(StockMovement.movement_type == q.movement_type)
        if q.period or q.start_date or q.end_date:
            tz = settings_service.load(db)["timezone"]
            r = resolve_range(q.period, q.start_date, q.end_date, tz)
            stmt = stmt.where(StockMovement.created_at >= r.start_utc, StockMovement.created_at < r.end_utc)
        rows, total = paginate(db, stmt, q.page, q.page_size)
        items = [{
            "id": m.id, "sku": m.product.sku, "product": m.product.name, "type": m.movement_type,
            "quantity_change": m.quantity_change, "stock_after": m.quantity_after, "reason": m.reason,
            "reference": f"{m.reference_type} #{m.reference_id}" if m.reference_type else None,
            "user": name, "at": m.created_at.isoformat(),
        } for m, name in rows]
        return page_result(items, total, q.page, q.page_size)
