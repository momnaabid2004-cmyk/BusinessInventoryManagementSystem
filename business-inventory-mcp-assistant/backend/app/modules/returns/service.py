"""Customer returns and sale cancellation (a controlled, auditable reversal)."""
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound, ValidationFailed
from app.core.security import Actor, Perm
from app.database.models import Return, ReturnItem, Sale, SaleItem
from app.modules.audit.service import audit
from app.modules.inventory.service import apply_movement
from app.modules.returns.schemas import ReturnCreate, SaleCancel
from app.modules.sales.service import sale_view
from app.utils.money import div_half_up, fmt


def _portion(amount: int, item: SaleItem, before: int, after: int) -> int:
    """Refund for units (before, after]. Cumulative rounding, so a full return refunds exactly."""
    return div_half_up(amount * after, item.quantity) - div_half_up(amount * before, item.quantity)


def _apply(db: Session, actor: Actor, sale: Sale, lines: list[tuple[SaleItem, int, bool]],
           reason: str, cancellation: bool) -> dict:
    record = Return(sale_id=sale.id, reason=reason, is_cancellation=cancellation,
                    refund_minor=0, tax_refund_minor=0, created_by=actor.user_id)
    db.add(record)
    db.flush()
    for item, quantity, restock in lines:
        before, after = item.returned_quantity, item.returned_quantity + quantity
        if after > item.quantity:
            raise Conflict(f"Only {item.quantity - before} unit(s) of {item.product.sku} can still be returned")
        net = _portion(item.net_minor, item, before, after)
        tax = _portion(item.tax_minor, item, before, after)
        item.returned_quantity = after
        record.items.append(ReturnItem(sale_item_id=item.id, quantity=quantity, restocked=restock,
                                       net_refund_minor=net, tax_refund_minor=tax))
        record.refund_minor += net + tax
        record.tax_refund_minor += tax
        if restock:
            apply_movement(db, actor, item.product_id, quantity, "return", reason=reason,
                           reference_type="return", reference_id=record.id)
    if cancellation:
        sale.status = "cancelled"
    elif all(i.returned_quantity == i.quantity for i in sale.items):
        sale.status = "returned"
    else:
        sale.status = "partially_returned"
    db.flush()
    audit(db, actor, "sale_cancelled" if cancellation else "return_recorded", "return", record.id,
          {"sale_id": sale.id, "refund": fmt(record.refund_minor), "reason": reason})
    return {"return_id": record.id, "refund": fmt(record.refund_minor),
            "tax_refund": fmt(record.tax_refund_minor), "sale": sale_view(db, actor, sale)}


def _sale(db: Session, sale_id: int) -> Sale:
    sale = db.get(Sale, sale_id)
    if not sale:
        raise NotFound(f"Sale #{sale_id} not found")
    if sale.status in ("cancelled", "returned"):
        raise Conflict(f"Sale #{sale_id} is already fully {sale.status}")
    return sale


def record_return(db: Session, actor: Actor, data: ReturnCreate) -> dict:
    actor.require(Perm.RETURNS_WRITE)
    sale = _sale(db, data.sale_id)
    by_sku = {i.product.sku.lower(): i for i in sale.items}
    lines, seen = [], set()
    for line in data.items:
        item = by_sku.get(line.sku.lower())
        if not item:
            raise ValidationFailed(f"{line.sku} is not part of sale #{sale.id}")
        if item.id in seen:
            raise ValidationFailed(f"{line.sku} appears twice")
        seen.add(item.id)
        lines.append((item, line.quantity, line.restock))
    return _apply(db, actor, sale, lines, data.reason, cancellation=False)


def cancel_sale(db: Session, actor: Actor, data: SaleCancel) -> dict:
    actor.require(Perm.RETURNS_WRITE)
    sale = _sale(db, data.sale_id)
    lines = [(i, i.quantity - i.returned_quantity, True) for i in sale.items if i.returned_quantity < i.quantity]
    return _apply(db, actor, sale, lines, data.reason, cancellation=True)
