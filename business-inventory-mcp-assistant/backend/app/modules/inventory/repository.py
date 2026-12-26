from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import Category, Inventory, Product, PurchaseOrder, PurchaseOrderItem
from app.modules.products import repository as products

NEEDS_RESTOCK = Inventory.quantity <= Product.reorder_level


def inventory_stmt(query: str, category: str | None, status: str):
    stmt = products.search_stmt(query, category, "active").join(Inventory, Inventory.product_id == Product.id)
    conditions = {
        "needs_restock": [NEEDS_RESTOCK],
        "low_stock": [NEEDS_RESTOCK, Inventory.quantity > 0],
        "out_of_stock": [Inventory.quantity <= 0],
        "in_stock": [Inventory.quantity > Product.reorder_level, Inventory.quantity > 0],
    }
    return stmt.where(*conditions.get(status, []))


def totals(db: Session) -> tuple[int, int, int]:
    """(units on hand, stock value at cost, stock value at selling price)"""
    on_hand = func.max(Inventory.quantity, 0)
    return db.execute(select(
        func.coalesce(func.sum(on_hand), 0),
        func.coalesce(func.sum(on_hand * Product.cost_price_minor), 0),
        func.coalesce(func.sum(on_hand * Product.selling_price_minor), 0),
    ).join(Product, Product.id == Inventory.product_id)).one()


def count(db: Session, *conditions) -> int:
    return db.scalar(select(func.count()).select_from(Product).join(Inventory, Inventory.product_id == Product.id)
                     .where(Product.is_active, *conditions)) or 0


def by_category(db: Session):
    return db.execute(
        select(Category.name, func.count(Product.id), func.coalesce(func.sum(func.max(Inventory.quantity, 0)), 0),
               func.coalesce(func.sum(func.max(Inventory.quantity, 0) * Product.cost_price_minor), 0))
        .join(Product, Product.category_id == Category.id).join(Inventory, Inventory.product_id == Product.id)
        .group_by(Category.id).order_by(Category.name)).all()


def quantities_on_order(db: Session) -> dict[int, int]:
    """Units already on open (draft or ordered) purchase orders, per product."""
    rows = db.execute(
        select(PurchaseOrderItem.product_id,
               func.sum(PurchaseOrderItem.quantity - PurchaseOrderItem.received_quantity))
        .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
        .where(PurchaseOrder.status.in_(("draft", "ordered", "partially_received")))
        .group_by(PurchaseOrderItem.product_id))
    return dict(rows.all())
