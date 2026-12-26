from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, ValidationFailed
from app.core.security import Actor, Perm
from app.database.models import Category, Inventory, Product, ProductSupplier
from app.database.session import read_session, retry_on_lock, write_session
from app.modules.audit.service import audit
from app.modules.inventory.service import apply_movement
from app.modules.products import repository
from app.modules.products.schemas import CategoryCreate, ProductCreate, ProductRef, ProductSearch, ProductUpdate
from app.schemas.common import page_result
from app.utils.money import fmt, to_minor
from app.utils.sql import paginate


def stock_status(quantity: int, reorder_level: int) -> str:
    if quantity <= 0:
        return "out_of_stock"
    return "low_stock" if quantity <= reorder_level else "in_stock"


def product_view(actor: Actor, p: Product) -> dict:
    quantity = p.inventory.quantity if p.inventory else 0
    data = {
        "id": p.id, "name": p.name, "sku": p.sku, "barcode": p.barcode, "category": p.category.name,
        "unit": p.unit, "selling_price": fmt(p.selling_price_minor), "stock": quantity,
        "reorder_level": p.reorder_level, "stock_status": stock_status(quantity, p.reorder_level),
        "is_active": p.is_active,
    }
    if actor.can(Perm.REPORTS_READ):
        data["cost_price"] = fmt(p.cost_price_minor)
    return data


def search_products(actor: Actor, q: ProductSearch) -> dict:
    actor.require(Perm.PRODUCTS_READ)
    with read_session() as db:
        stmt = repository.search_stmt(q.query, q.category, q.active)
        rows, total = paginate(db, stmt, q.page, q.page_size)
        return page_result([product_view(actor, p) for (p,) in rows], total, q.page, q.page_size)


def product_details(actor: Actor, ref: ProductRef) -> dict:
    actor.require(Perm.PRODUCTS_READ)
    with read_session() as db:
        p = repository.get_product(db, ref.product_id, ref.sku)
        data = product_view(actor, p) | {
            "description": p.description,
            "created_at": p.created_at.isoformat(), "updated_at": p.updated_at.isoformat(),
        }
        if actor.can(Perm.SUPPLIERS_READ):
            links = db.scalars(select(ProductSupplier).where(ProductSupplier.product_id == p.id))
            data["suppliers"] = [{
                "supplier_id": l.supplier_id, "name": l.supplier.name, "is_preferred": l.is_preferred,
                "supplier_cost": None if l.supplier_cost_minor is None else fmt(l.supplier_cost_minor),
            } for l in links]
        return data


def list_categories(actor: Actor) -> list[dict]:
    actor.require(Perm.PRODUCTS_READ)
    with read_session() as db:
        rows = db.execute(select(Category.id, Category.name, func.count(Product.id))
                          .outerjoin(Product, Product.category_id == Category.id)
                          .group_by(Category.id).order_by(Category.name))
        return [{"id": i, "name": n, "product_count": c} for i, n, c in rows]


def _category(db: Session, name: str) -> Category:
    category = db.scalar(select(Category).where(Category.name == name))
    if not category:
        category = Category(name=name)
        db.add(category)
        db.flush()
    return category


def _ensure_unique(db: Session, sku: str | None, barcode: str | None, ignore_id: int | None = None):
    for column, value, label in ((Product.sku, sku, "SKU"), (Product.barcode, barcode, "Barcode")):
        if value:
            other = db.scalar(select(Product.id).where(column == value))
            if other and other != ignore_id:
                raise Conflict(f"{label} '{value}' is already used by another product", code="duplicate")


@retry_on_lock
def create_category(actor: Actor, data: CategoryCreate) -> dict:
    actor.require(Perm.PRODUCTS_WRITE)
    with write_session() as db:
        if db.scalar(select(Category.id).where(Category.name == data.name)):
            raise Conflict("That category already exists", code="duplicate")
        category = _category(db, data.name)
        audit(db, actor, "category_created", "category", category.id, {"name": data.name})
        return {"id": category.id, "name": category.name, "product_count": 0}


@retry_on_lock
def create_product(actor: Actor, data: ProductCreate) -> dict:
    actor.require(Perm.PRODUCTS_WRITE)
    with write_session() as db:
        barcode = data.barcode or None
        _ensure_unique(db, data.sku, barcode)
        product = Product(
            name=data.name, sku=data.sku, barcode=barcode, description=data.description,
            category_id=_category(db, data.category).id, unit=data.unit,
            cost_price_minor=to_minor(data.cost_price, "cost_price"),
            selling_price_minor=to_minor(data.selling_price, "selling_price"),
            reorder_level=data.reorder_level,
        )
        db.add(product)
        db.flush()
        db.add(Inventory(product_id=product.id, quantity=0))
        db.flush()
        if data.opening_stock:
            apply_movement(db, actor, product.id, data.opening_stock, "opening", reason="Opening stock")
        audit(db, actor, "product_created", "product", product.id, {"sku": data.sku})
        db.refresh(product)
        return product_view(actor, product)


@retry_on_lock
def update_product(actor: Actor, product_id: int, data: ProductUpdate) -> dict:
    """Products are never deleted; set is_active=false to retire one and keep its history."""
    actor.require(Perm.PRODUCTS_WRITE)
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise ValidationFailed("Nothing to update")
    with write_session() as db:
        product = repository.get_product(db, product_id)
        _ensure_unique(db, changes.get("sku"), changes.get("barcode"), product.id)
        for key, value in changes.items():
            if key == "barcode":
                product.barcode = value or None
            elif value is None:
                raise ValidationFailed(f"{key} cannot be empty")
            elif key == "category":
                product.category = _category(db, value)
            elif key in ("cost_price", "selling_price"):
                setattr(product, f"{key}_minor", to_minor(value, key))
            else:
                setattr(product, key, value)
        audit(db, actor, "product_updated", "product", product.id,
              {k: str(v) for k, v in changes.items()})
        db.flush()
        return product_view(actor, product)
