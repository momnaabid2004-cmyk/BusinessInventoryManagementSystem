from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Timestamps, UTCDateTime, utcnow

MOVEMENT_TYPES = ("opening", "purchase", "sale", "adjustment", "return", "writeoff", "reversal")


class Category(Timestamps, Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80, collation="NOCASE"), unique=True)


class Product(Timestamps, Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("cost_price_minor >= 0", name="cost"),
        CheckConstraint("selling_price_minor >= 0", name="price"),
        CheckConstraint("reorder_level >= 0", name="reorder"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), index=True)
    sku: Mapped[str] = mapped_column(String(40, collation="NOCASE"), unique=True)
    barcode: Mapped[str | None] = mapped_column(String(40), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    unit: Mapped[str] = mapped_column(String(20), default="piece")
    cost_price_minor: Mapped[int]
    selling_price_minor: Mapped[int]
    reorder_level: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)

    category: Mapped[Category] = relationship(lazy="joined")
    inventory: Mapped["Inventory"] = relationship(lazy="joined", back_populates="product", uselist=False)


class Inventory(Base):
    """Current quantity per product. Changes only through inventory.service.apply_movement.
    Non-negativity is enforced there because backorders are an optional setting."""
    __tablename__ = "inventory"
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
    product: Mapped[Product] = relationship(back_populates="inventory")


class StockMovement(Base):
    """Append-only stock ledger."""
    __tablename__ = "stock_movements"
    __table_args__ = (
        CheckConstraint("quantity_change != 0", name="nonzero"),
        CheckConstraint("movement_type IN (%s)" % ",".join(f"'{t}'" for t in MOVEMENT_TYPES), name="type"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    movement_type: Mapped[str] = mapped_column(String(12))
    quantity_change: Mapped[int]
    quantity_after: Mapped[int]
    reason: Mapped[str] = mapped_column(String(300), default="")
    reference_type: Mapped[str | None] = mapped_column(String(30))
    reference_id: Mapped[int | None]
    reverses_movement_id: Mapped[int | None] = mapped_column(ForeignKey("stock_movements.id"), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    product: Mapped[Product] = relationship(lazy="joined")
