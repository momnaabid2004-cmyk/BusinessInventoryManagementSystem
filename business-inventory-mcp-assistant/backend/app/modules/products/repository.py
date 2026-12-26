from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound, ValidationFailed
from app.database.models import Category, Product
from app.utils.sql import like


def search_stmt(query: str, category: str | None, active: str):
    stmt = select(Product).join(Product.category).order_by(Product.name, Product.id)
    if query:
        pattern = like(query)
        stmt = stmt.where(or_(*(column.ilike(pattern, escape="\\") for column in (
            Product.name, Product.sku, Product.barcode, Product.description, Category.name))))
    if category:
        stmt = stmt.where(func.lower(Category.name) == category.lower())
    if active != "all":
        stmt = stmt.where(Product.is_active == (active == "active"))
    return stmt


def get_product(db: Session, product_id: int | None = None, sku: str | None = None) -> Product:
    """Exact lookup. Never guesses between similar products."""
    if product_id:
        product = db.get(Product, product_id)
    elif sku:
        product = db.scalar(select(Product).where(Product.sku == sku)) or db.scalar(
            select(Product).where(Product.barcode == sku))
    else:
        raise ValidationFailed("Provide a product_id or sku")
    if not product:
        raise NotFound(f"Product not found: {product_id or sku}. Use search_products to find it.")
    return product
