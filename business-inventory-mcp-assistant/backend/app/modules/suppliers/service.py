from pydantic import Field
from sqlalchemy import func, or_, select, update

from app.core.exceptions import Conflict, NotFound, ValidationFailed
from app.core.security import Actor, Perm
from app.database.models import ProductSupplier, PurchaseOrder, Supplier
from app.database.session import read_session, retry_on_lock, write_session
from app.modules.audit.service import audit
from app.modules.products import repository as products
from app.schemas.common import Id, Input, Money, PageQuery, Query, page_result
from app.utils.money import fmt, to_minor
from app.utils.sql import like, paginate

EMAIL = r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$"


class SupplierSearch(PageQuery):
    query: Query = ""


class SupplierRef(Input):
    supplier_id: Id


class SupplierCreate(Input):
    name: str = Field(min_length=1, max_length=120)
    contact_person: str = Field("", max_length=120)
    phone: str = Field("", max_length=30, pattern=r"^[0-9+()\- ]*$")
    email: str = Field("", max_length=160, pattern=EMAIL)
    address: str = Field("", max_length=300)


class SupplierUpdate(Input):
    name: str | None = Field(None, min_length=1, max_length=120)
    contact_person: str | None = Field(None, max_length=120)
    phone: str | None = Field(None, max_length=30, pattern=r"^[0-9+()\- ]*$")
    email: str | None = Field(None, max_length=160, pattern=EMAIL)
    address: str | None = Field(None, max_length=300)
    is_active: bool | None = None


class ProductLink(Input):
    sku: Query = Field(min_length=1)
    supplier_cost: Money | None = None
    is_preferred: bool = False


def _view(s: Supplier) -> dict:
    return {"id": s.id, "name": s.name, "contact_person": s.contact_person, "phone": s.phone,
            "email": s.email, "address": s.address, "is_active": s.is_active}


def _get(db, supplier_id: int) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise NotFound(f"Supplier #{supplier_id} not found")
    return supplier


def search_suppliers(actor: Actor, q: SupplierSearch) -> dict:
    actor.require(Perm.SUPPLIERS_READ)
    with read_session() as db:
        stmt = select(Supplier).order_by(Supplier.name)
        if q.query:
            pattern = like(q.query)
            stmt = stmt.where(or_(*(c.ilike(pattern, escape="\\") for c in (
                Supplier.name, Supplier.contact_person, Supplier.phone, Supplier.email))))
        rows, total = paginate(db, stmt, q.page, q.page_size)
        return page_result([_view(s) for (s,) in rows], total, q.page, q.page_size)


def supplier_details(actor: Actor, supplier_id: int) -> dict:
    """Contact details, supplied products and purchase history."""
    actor.require(Perm.SUPPLIERS_READ)
    with read_session() as db:
        supplier = _get(db, supplier_id)
        links = db.scalars(select(ProductSupplier).where(ProductSupplier.supplier_id == supplier_id))
        orders = db.scalars(select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id)
                            .order_by(PurchaseOrder.id.desc()).limit(50))
        return _view(supplier) | {
            "products": [{"sku": l.product.sku, "name": l.product.name, "is_preferred": l.is_preferred,
                          "supplier_cost": None if l.supplier_cost_minor is None else fmt(l.supplier_cost_minor)}
                         for l in links],
            "purchase_history": [{
                "purchase_order_id": o.id, "status": o.status, "created_at": o.created_at.isoformat(),
                "total": fmt(sum(i.quantity * i.unit_cost_minor for i in o.items)),
                "items": ", ".join(f"{i.quantity}x {i.product.name}" for i in o.items),
            } for o in orders],
        }


@retry_on_lock
def create_supplier(actor: Actor, data: SupplierCreate) -> dict:
    actor.require(Perm.SUPPLIERS_WRITE)
    with write_session() as db:
        if db.scalar(select(Supplier.id).where(Supplier.name == data.name)):
            raise Conflict("A supplier with that name already exists", code="duplicate")
        supplier = Supplier(**data.model_dump())
        db.add(supplier)
        db.flush()
        audit(db, actor, "supplier_created", "supplier", supplier.id, {"name": data.name})
        return _view(supplier)


@retry_on_lock
def update_supplier(actor: Actor, supplier_id: int, data: SupplierUpdate) -> dict:
    actor.require(Perm.SUPPLIERS_WRITE)
    changes = data.model_dump(exclude_unset=True)
    if not changes or any(v is None for v in changes.values()):
        raise ValidationFailed("Provide at least one non-empty field")
    with write_session() as db:
        supplier = _get(db, supplier_id)
        if "name" in changes:
            other = db.scalar(select(Supplier.id).where(Supplier.name == changes["name"]))
            if other and other != supplier_id:
                raise Conflict("A supplier with that name already exists", code="duplicate")
        for key, value in changes.items():
            setattr(supplier, key, value)
        audit(db, actor, "supplier_updated", "supplier", supplier.id, {"fields": sorted(changes)})
        db.flush()
        return _view(supplier)


@retry_on_lock
def link_product(actor: Actor, supplier_id: int, data: ProductLink) -> dict:
    actor.require(Perm.SUPPLIERS_WRITE)
    with write_session() as db:
        _get(db, supplier_id)
        product = products.get_product(db, sku=data.sku)
        if data.is_preferred:
            db.execute(update(ProductSupplier).where(ProductSupplier.product_id == product.id)
                       .values(is_preferred=False))
        has_any = db.scalar(select(func.count()).select_from(ProductSupplier)
                            .where(ProductSupplier.product_id == product.id))
        db.merge(ProductSupplier(
            product_id=product.id, supplier_id=supplier_id, is_preferred=data.is_preferred or not has_any,
            supplier_cost_minor=None if data.supplier_cost is None else to_minor(data.supplier_cost)))
        audit(db, actor, "supplier_product_linked", "supplier", supplier_id, {"sku": product.sku})
        return {"supplier_id": supplier_id, "sku": product.sku}
