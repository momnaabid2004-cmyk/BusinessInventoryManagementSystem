from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database.models import Category, Product, Return, ReturnItem, Sale, SaleItem
from app.utils.periods import DateRange
from app.utils.sql import like


def sales_stmt(r: DateRange, product: str | None):
    stmt = (select(Sale).where(Sale.created_at >= r.start_utc, Sale.created_at < r.end_utc)
            .order_by(Sale.id.desc()))
    if product:
        pattern = like(product)
        matching = (select(SaleItem.sale_id).join(Product, Product.id == SaleItem.product_id)
                    .where(or_(Product.name.ilike(pattern, escape="\\"), Product.sku.ilike(pattern, escape="\\"))))
        stmt = stmt.where(Sale.id.in_(matching))
    return stmt


def line_items(db: Session, r: DateRange, category: str | None) -> list[tuple]:
    """Sale lines in the range (cancelled sales excluded) with their product and returns."""
    stmt = (select(SaleItem, Sale, Product, Category.name)
            .join(Sale, Sale.id == SaleItem.sale_id).join(Product, Product.id == SaleItem.product_id)
            .join(Category, Category.id == Product.category_id)
            .where(Sale.created_at >= r.start_utc, Sale.created_at < r.end_utc, Sale.status != "cancelled"))
    if category:
        stmt = stmt.where(func.lower(Category.name) == category.lower())
    return db.execute(stmt).unique().all()


def returns_by_item(db: Session, item_ids: list[int]) -> dict[int, tuple[int, int, int]]:
    """{sale_item_id: (net refunded, tax refunded, units restocked)}"""
    result: dict[int, tuple[int, int, int]] = {}
    for start in range(0, len(item_ids), 500):
        rows = db.execute(
            select(ReturnItem.sale_item_id, func.sum(ReturnItem.net_refund_minor),
                   func.sum(ReturnItem.tax_refund_minor),
                   func.sum(ReturnItem.quantity * ReturnItem.restocked))
            .join(Return, Return.id == ReturnItem.return_id)
            .where(ReturnItem.sale_item_id.in_(item_ids[start:start + 500]))
            .group_by(ReturnItem.sale_item_id))
        result.update({i: (net, tax, int(units)) for i, net, tax, units in rows})
    return result
