from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, UTCDateTime, utcnow
from app.database.models.catalog import Product

SALE_STATUSES = ("completed", "partially_returned", "returned", "cancelled")


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (
        CheckConstraint("status IN ('completed','partially_returned','returned','cancelled')", name="status"),
        CheckConstraint("total_minor >= 0 AND discount_minor >= 0 AND tax_minor >= 0", name="amounts"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    subtotal_minor: Mapped[int]
    discount_minor: Mapped[int]
    tax_minor: Mapped[int]
    total_minor: Mapped[int]
    tax_rate_bps: Mapped[int]
    notes: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    items: Mapped[list["SaleItem"]] = relationship(back_populates="sale", lazy="selectin",
                                                   order_by="SaleItem.id")


class SaleItem(Base):
    """Prices and cost are snapshots taken at the time of sale."""
    __tablename__ = "sale_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("returned_quantity >= 0 AND returned_quantity <= quantity", name="returned"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int]
    returned_quantity: Mapped[int] = mapped_column(default=0)
    unit_price_minor: Mapped[int]
    unit_cost_minor: Mapped[int]
    discount_minor: Mapped[int]   # line discount + share of the order discount
    net_minor: Mapped[int]        # after discounts, before tax
    tax_minor: Mapped[int]
    sale: Mapped[Sale] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")


class Return(Base):
    __tablename__ = "returns"
    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    reason: Mapped[str] = mapped_column(String(300))
    is_cancellation: Mapped[bool] = mapped_column(default=False)
    refund_minor: Mapped[int]     # includes refunded tax
    tax_refund_minor: Mapped[int]
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    items: Mapped[list["ReturnItem"]] = relationship(lazy="selectin")


class ReturnItem(Base):
    __tablename__ = "return_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    return_id: Mapped[int] = mapped_column(ForeignKey("returns.id"), index=True)
    sale_item_id: Mapped[int] = mapped_column(ForeignKey("sale_items.id"), index=True)
    quantity: Mapped[int]
    restocked: Mapped[bool]
    net_refund_minor: Mapped[int]
    tax_refund_minor: Mapped[int]
