import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="inventory-tests-")
os.environ.update({
    "APP_ENV": "test", "DATABASE_URL": f"sqlite:///{_tmp}/test.db", "CHECKPOINT_DB_PATH": f"{_tmp}/cp.db",
    "JWT_SECRET": "test-secret-" + "x" * 40, "OPENAI_API_KEY": "", "GEMINI_API_KEY": "", "LLM_PROVIDER": "auto",
    "MCP_TRANSPORT": "stdio", "MCP_ACTOR": "", "MCP_ALLOW_CONFIRM": "false", "COOKIE_SECURE": "false",
    "BUSINESS_TIMEZONE": "Asia/Karachi", "CURRENCY": "PKR",
})

import pytest  # noqa: E402

from app.core.ratelimit import limiter  # noqa: E402
from app.core.security import Actor, hash_password  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.models import User  # noqa: E402
from app.database.session import get_engine, read_session, write_session  # noqa: E402
from app.modules.products import service as products  # noqa: E402
from app.modules.products.schemas import ProductCreate  # noqa: E402
from app.modules.suppliers import service as suppliers  # noqa: E402

PASSWORD = "Test-Password-123"
_HASH = hash_password(PASSWORD)


@pytest.fixture(autouse=True)
def database():
    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with write_session() as db:
        for i, role in enumerate(("admin", "manager", "staff"), 1):
            db.add(User(id=i, username=role, password_hash=_HASH, role=role))
    limiter.reset()


@pytest.fixture
def admin():
    return Actor(1, "admin", "admin", can_confirm=True)


@pytest.fixture
def manager():
    return Actor(2, "manager", "manager", can_confirm=True)


@pytest.fixture
def staff():
    return Actor(3, "staff", "staff", can_confirm=True)


@pytest.fixture
def shop(admin):
    """APPLE: 10 in stock at 10.50 (cost 8.00). BULB: 3 in stock, reorder 5. One supplier."""
    apple = products.create_product(admin, ProductCreate(
        name="Apple Juice", sku="APPLE", barcode="111", category="Beverages", cost_price="8.00",
        selling_price="10.50", reorder_level=4, opening_stock=10))
    bulb = products.create_product(admin, ProductCreate(
        name="LED Bulb", sku="BULB", category="Electronics", cost_price="200", selling_price="300",
        reorder_level=5, opening_stock=3))
    supplier = suppliers.create_supplier(admin, suppliers.SupplierCreate(name="Acme"))
    suppliers.link_product(admin, supplier["id"], suppliers.ProductLink(sku="BULB", is_preferred=True))
    return {"apple": apple["id"], "bulb": bulb["id"], "supplier": supplier["id"]}


def stock(sku: str) -> int:
    from app.modules.products import repository

    with read_session() as db:
        return repository.get_product(db, sku=sku).inventory.quantity


def count(model) -> int:
    with read_session() as db:
        return db.query(model).count()
