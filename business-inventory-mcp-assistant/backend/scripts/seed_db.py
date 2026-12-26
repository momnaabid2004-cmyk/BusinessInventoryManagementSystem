"""Load demo users and sample business data into an empty database.  Usage: python scripts/seed_db.py

Passwords come from SEED_ADMIN_PASSWORD / SEED_MANAGER_PASSWORD / SEED_STAFF_PASSWORD. In development they
fall back to documented demo values; production refuses to seed without them.
"""
import os
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dotenv import load_dotenv  # noqa: E402
from sqlalchemy import select, update  # noqa: E402

from init_db import upgrade  # noqa: E402
from app.core.config import BACKEND_DIR, get_settings  # noqa: E402
from app.core.security import Actor, hash_password  # noqa: E402
from app.database.base import utcnow  # noqa: E402
from app.database.models import (Product, PurchaseOrder, Return, Sale, StockMovement, User)  # noqa: E402
from app.database.session import write_session  # noqa: E402
from app.modules.actions.service import execute_now  # noqa: E402
from app.modules.products import service as products  # noqa: E402
from app.modules.products.schemas import ProductCreate  # noqa: E402
from app.modules.purchasing import service as purchasing  # noqa: E402
from app.modules.purchasing.schemas import PurchaseOrderCreate, ReceiveOrder  # noqa: E402
from app.modules.returns.schemas import ReturnCreate  # noqa: E402
from app.modules.sales.schemas import SaleCreate  # noqa: E402
from app.modules.suppliers import service as suppliers  # noqa: E402

DEMO_PASSWORDS = {"admin": "Admin-Demo-123", "manager": "Manager-Demo-123", "staff": "Staff-Demo-123"}

# sku, name, category, unit, cost, price, reorder level, opening stock, barcode
PRODUCTS = [
    ("RICE-5", "Basmati Rice 5kg", "Grocery", "pack", "1500", "1800", 5, 30, "8964000000011"),
    ("OIL-1", "Cooking Oil 1L", "Grocery", "litre", "520", "580", 10, 24, "8964000000028"),
    ("SUGAR-1", "Sugar 1kg", "Grocery", "pack", "135", "155", 15, 60, "8964000000035"),
    ("SKU-100", "Mineral Water 1.5L", "Beverages", "piece", "70", "100", 24, 96, "8964000000042"),
    ("TEA-450", "Black Tea 450g", "Beverages", "pack", "820", "950", 6, 8, None),
    ("JUICE-1", "Mango Juice 1L", "Beverages", "piece", "210", "260", 10, 16, None),
    ("SOAP-1", "Bath Soap", "Household", "piece", "110", "150", 20, 80, None),
    ("DET-1", "Detergent 1kg", "Household", "pack", "390", "460", 8, 10, None),
    ("BULB-12", "LED Bulb 12W", "Electronics", "piece", "220", "320", 10, 25, None),
    ("CHGR-20", "USB Charger 20W", "Electronics", "piece", "650", "950", 5, 9, None),
    ("BATT-AA", "AA Batteries (4)", "Electronics", "pack", "180", "260", 12, 15, None),
]


def _backdate(db, model, row_id: int, days: int, *movement_reference):
    when = utcnow() - timedelta(days=days)
    db.execute(update(model).where(model.id == row_id).values(created_at=when))
    if movement_reference:
        db.execute(update(StockMovement).where(StockMovement.reference_type == movement_reference[0],
                                               StockMovement.reference_id == row_id).values(created_at=when))


def seed() -> None:
    load_dotenv(BACKEND_DIR / ".env")
    upgrade()
    production = get_settings().app_env == "production"
    with write_session() as db:
        if db.scalar(select(User.id).limit(1)) or db.scalar(select(Product.id).limit(1)):
            print("Database already contains data; nothing was changed.")
            return
        ids = {}
        for username, demo in DEMO_PASSWORDS.items():
            password = os.getenv(f"SEED_{username.upper()}_PASSWORD") or ("" if production else demo)
            if len(password) < 10:
                raise SystemExit(f"Set SEED_{username.upper()}_PASSWORD (at least 10 characters)")
            user = User(username=username, full_name=f"Demo {username.title()}", role=username,
                        password_hash=hash_password(password))
            db.add(user)
            db.flush()
            ids[username] = user.id

    admin = Actor(ids["admin"], "admin", "admin", can_confirm=True)
    staff = Actor(ids["staff"], "staff", "staff", can_confirm=True)

    for sku, name, category, unit, cost, price, level, stock, barcode in PRODUCTS:
        products.create_product(admin, ProductCreate(
            sku=sku, name=name, category=category, unit=unit, cost_price=cost, selling_price=price,
            reorder_level=level, opening_stock=stock, barcode=barcode))

    supplies = {
        ("Karachi Wholesale Traders", "Ahmed Khan", "0300-0000001"): ["RICE-5", "OIL-1", "SUGAR-1"],
        ("Indus Beverages", "Sana Ali", "0300-0000002"): ["SKU-100", "TEA-450", "JUICE-1"],
        ("HomeCare Distributors", "Bilal Raza", "0300-0000003"): ["SOAP-1", "DET-1"],
        ("Bright Electronics", "Hina Shah", "0300-0000004"): ["BULB-12", "CHGR-20", "BATT-AA"],
    }
    supplier_ids = []
    for (name, contact, phone), skus in supplies.items():
        supplier = suppliers.create_supplier(admin, suppliers.SupplierCreate(
            name=name, contact_person=contact, phone=phone))
        supplier_ids.append(supplier["id"])
        for sku in skus:
            suppliers.link_product(admin, supplier["id"], suppliers.ProductLink(sku=sku, is_preferred=True))

    # (days ago, seller, [(sku, qty)], discount)
    sales = [
        (40, staff, [("RICE-5", 2), ("SUGAR-1", 5)], "0"), (25, staff, [("SKU-100", 20)], "0"),
        (12, admin, [("BULB-12", 6), ("BATT-AA", 4)], "50"), (8, staff, [("TEA-450", 3), ("OIL-1", 6)], "0"),
        (6, staff, [("SOAP-1", 12), ("DET-1", 4)], "0"), (4, admin, [("CHGR-20", 6), ("BULB-12", 5)], "0"),
        (2, staff, [("JUICE-1", 12), ("SKU-100", 30)], "100"), (1, staff, [("OIL-1", 12), ("RICE-5", 3)], "0"),
        (0, staff, [("TEA-450", 5), ("SKU-100", 10), ("SOAP-1", 6)], "0"),
    ]
    for days, seller, lines, discount in sales:
        sale = execute_now("record_sale", seller, SaleCreate(
            items=[{"sku": s, "quantity": q} for s, q in lines], discount=discount))
        with write_session() as db:
            _backdate(db, Sale, sale["sale_id"], days, "sale")
        if days == 6:
            returned = execute_now("record_return", admin, ReturnCreate(
                sale_id=sale["sale_id"], reason="Customer changed mind",
                items=[{"sku": "SOAP-1", "quantity": 2}]))
            with write_session() as db:
                _backdate(db, Return, returned["return_id"], 5, "return")

    execute_now("adjust_stock", admin, _adjustment("JUICE-1", -1, "writeoff", "Damaged carton"))

    # One partially received order, one waiting, one draft.
    def order(supplier_index, lines, submit=True):
        created = purchasing.create_order(admin, PurchaseOrderCreate(
            supplier_id=supplier_ids[supplier_index], items=[{"sku": s, "quantity": q} for s, q in lines]))
        if submit:
            purchasing.change_status(admin, created["purchase_order_id"], "submit")
        return created["purchase_order_id"]

    first = order(0, [("RICE-5", 10), ("OIL-1", 24)])
    execute_now("receive_purchase_order", admin, ReceiveOrder(
        purchase_order_id=first, items=[{"sku": "RICE-5", "quantity": 10}]))
    order(3, [("CHGR-20", 10)])
    order(2, [("DET-1", 12)], submit=False)
    with write_session() as db:
        db.execute(update(PurchaseOrder).where(PurchaseOrder.id == first)
                   .values(created_at=utcnow() - timedelta(days=3)))
    print("Demo data loaded. Demo logins: admin / manager / staff (see README for passwords).")


def _adjustment(sku, change, kind, reason):
    from app.modules.inventory.schemas import StockAdjustment

    return StockAdjustment(sku=sku, quantity_change=change, kind=kind, reason=reason)


if __name__ == "__main__":
    seed()
