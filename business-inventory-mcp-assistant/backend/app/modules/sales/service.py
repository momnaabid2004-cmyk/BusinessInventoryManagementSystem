"""Sales recording and reporting. All arithmetic is integer minor units."""
from collections import defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, NotFound, ValidationFailed
from app.core.security import Actor, Perm
from app.database.models import Return, Sale, SaleItem, User
from app.database.session import read_session
from app.modules.audit.service import audit
from app.modules.inventory.service import apply_movement
from app.modules.products import repository as products
from app.modules.sales import repository
from app.modules.sales.schemas import SaleCreate, SaleSearch, SummaryQuery, TopProductsQuery
from app.modules.settings import service as settings_service
from app.schemas.common import page_result
from app.utils.money import allocate, div_half_up, fmt, to_minor
from app.utils.periods import resolve_range
from app.utils.sql import paginate


def record_sale(db: Session, actor: Actor, data: SaleCreate) -> dict:
    """Validate, price, deduct stock and audit: all in the caller's transaction."""
    actor.require(Perm.SALES_CREATE)
    business = settings_service.load(db)

    lines, seen = [], set()
    for line in data.items:
        product = products.get_product(db, sku=line.sku)
        if product.id in seen:
            raise ValidationFailed(f"{product.sku} appears twice; combine it into one line")
        seen.add(product.id)
        if not product.is_active:
            raise Conflict(f"{product.name} is inactive and cannot be sold")
        gross = product.selling_price_minor * line.quantity
        line_discount = to_minor(line.discount, "discount")
        if line_discount > gross:
            raise ValidationFailed(f"Discount on {product.sku} is larger than the line amount")
        lines.append((product, line.quantity, gross, line_discount))

    subtotal = sum(gross for _, _, gross, _ in lines)
    after_line = [gross - d for _, _, gross, d in lines]
    order_discount = to_minor(data.discount, "discount")
    if order_discount > sum(after_line):
        raise ValidationFailed("The sale discount is larger than the sale amount")
    shares = allocate(order_discount, after_line)
    nets = [amount - share for amount, share in zip(after_line, shares)]
    tax = div_half_up(sum(nets) * business["tax_rate_bps"], 10_000)  # tax rounded once per sale
    taxes = allocate(tax, nets)
    discount = sum(d for *_, d in lines) + order_discount

    sale = Sale(subtotal_minor=subtotal, discount_minor=discount, tax_minor=tax,
                total_minor=sum(nets) + tax, tax_rate_bps=business["tax_rate_bps"],
                notes=data.notes, created_by=actor.user_id)
    db.add(sale)
    db.flush()
    for (product, quantity, gross, line_discount), share, net, line_tax in zip(lines, shares, nets, taxes):
        sale.items.append(SaleItem(
            product_id=product.id, quantity=quantity, unit_price_minor=product.selling_price_minor,
            unit_cost_minor=product.cost_price_minor, discount_minor=line_discount + share,
            net_minor=net, tax_minor=line_tax, product=product))
        apply_movement(db, actor, product.id, -quantity, "sale", reason=f"Sale #{sale.id}",
                       reference_type="sale", reference_id=sale.id,
                       allow_negative=business["allow_backorder"])
    db.flush()
    audit(db, actor, "sale_recorded", "sale", sale.id, {"total": fmt(sale.total_minor)})
    return sale_view(db, actor, sale)


def sale_view(db: Session, actor: Actor, sale: Sale) -> dict:
    business = settings_service.load(db)
    returns = db.scalars(select(Return).where(Return.sale_id == sale.id).order_by(Return.id)).all()
    return {
        "sale_id": sale.id, "status": sale.status, "currency": business["currency"],
        "at": sale.created_at.isoformat(),
        "local_time": sale.created_at.astimezone(ZoneInfo(business["timezone"])).strftime("%Y-%m-%d %H:%M"),
        "cashier": db.get(User, sale.created_by).username,
        "items": [{
            "sale_item_id": i.id, "sku": i.product.sku, "name": i.product.name, "quantity": i.quantity,
            "returned_quantity": i.returned_quantity, "unit_price": fmt(i.unit_price_minor),
            "discount": fmt(i.discount_minor), "line_total": fmt(i.net_minor + i.tax_minor),
        } for i in sale.items],
        "subtotal": fmt(sale.subtotal_minor), "discount": fmt(sale.discount_minor),
        "tax": fmt(sale.tax_minor), "total": fmt(sale.total_minor),
        "refunded": fmt(sum(r.refund_minor for r in returns)),
        "returns": [{"return_id": r.id, "reason": r.reason, "refund": fmt(r.refund_minor),
                     "at": r.created_at.isoformat()} for r in returns],
        "notes": sale.notes,
    }


def get_sale(actor: Actor, sale_id: int) -> dict:
    actor.require(Perm.SALES_READ)
    with read_session() as db:
        sale = db.get(Sale, sale_id)
        if not sale:
            raise NotFound(f"Sale #{sale_id} not found")
        return sale_view(db, actor, sale)


def search_sales(actor: Actor, q: SaleSearch) -> dict:
    actor.require(Perm.SALES_READ)
    with read_session() as db:
        business = settings_service.load(db)
        r = resolve_range(q.period, q.start_date, q.end_date, business["timezone"], default="last_30_days")
        rows, total = paginate(db, repository.sales_stmt(r, q.product), q.page, q.page_size)
        tz = ZoneInfo(business["timezone"])
        items = [{
            "sale_id": s.id, "local_time": s.created_at.astimezone(tz).strftime("%Y-%m-%d %H:%M"),
            "status": s.status, "items": ", ".join(f"{i.quantity}x {i.product.name}" for i in s.items),
            "total": fmt(s.total_minor),
        } for (s,) in rows]
        return page_result(items, total, q.page, q.page_size) | {"range": r.describe(),
                                                                "currency": business["currency"]}


def _aggregate(db: Session, q: SummaryQuery, default: str):
    business = settings_service.load(db)
    r = resolve_range(q.period, q.start_date, q.end_date, business["timezone"], default=default)
    rows = repository.line_items(db, r, q.category)
    returned = repository.returns_by_item(db, [item.id for item, *_ in rows])
    return business, r, rows, returned


def sales_summary(actor: Actor, q: SummaryQuery) -> dict:
    """Figures are net of all returns made to date on sales from the period."""
    actor.require(Perm.SALES_READ)
    with read_session() as db:
        business, r, rows, returned = _aggregate(db, q, "last_7_days")
        tz = ZoneInfo(business["timezone"])
        totals = defaultdict(int)
        daily: dict = defaultdict(int)
        sales_ids = set()
        for item, sale, _product, _category in rows:
            net_refund, tax_refund, restocked = returned.get(item.id, (0, 0, 0))
            units = item.quantity - item.returned_quantity
            net = item.net_minor - net_refund
            totals["gross"] += item.net_minor + item.discount_minor
            totals["discounts"] += item.discount_minor
            totals["refunds"] += net_refund
            totals["revenue"] += net
            totals["tax"] += item.tax_minor - tax_refund
            totals["units"] += units
            totals["cogs"] += item.unit_cost_minor * (item.quantity - restocked)
            daily[sale.created_at.astimezone(tz).date()] += net
            if units:
                sales_ids.add(sale.id)
        count = len(sales_ids)
        data = {
            "range": r.describe(), "category": q.category, "currency": business["currency"],
            "transaction_count": count, "units_sold": totals["units"],
            "gross_sales": fmt(totals["gross"]), "discounts": fmt(totals["discounts"]),
            "refunds_excluding_tax": fmt(totals["refunds"]), "revenue": fmt(totals["revenue"]),
            "tax_collected": fmt(totals["tax"]),
            "total_collected": fmt(totals["revenue"] + totals["tax"]),
            "average_order_value": fmt(div_half_up(totals["revenue"], count) if count else 0),
            "basis": "Revenue = gross sales - discounts - refunds, excluding tax. "
                     "Average order value = revenue / transaction count.",
        }
        if actor.can(Perm.REPORTS_READ):
            data["cost_of_goods_sold"] = fmt(totals["cogs"])
            data["gross_profit"] = fmt(totals["revenue"] - totals["cogs"])
            data["basis"] += " Gross profit = revenue - cost of goods sold (not net profit)."
        days = (r.end_date - r.start_date).days + 1
        if days <= 92:
            data["daily"] = [{"date": (d := r.start_date + timedelta(n)).isoformat(),
                              "revenue": fmt(daily.get(d, 0))} for n in range(days)]
        return data


def top_products(actor: Actor, q: TopProductsQuery) -> dict:
    actor.require(Perm.SALES_READ)
    with read_session() as db:
        business, r, rows, returned = _aggregate(db, q, "this_month")
        stats: dict[int, list] = {}
        for item, _sale, product, category in rows:
            entry = stats.setdefault(product.id, [product.sku, product.name, category, 0, 0])
            entry[3] += item.quantity - item.returned_quantity
            entry[4] += item.net_minor - returned.get(item.id, (0, 0, 0))[0]
        key = 3 if q.by == "units" else 4
        ranked = sorted((e for e in stats.values() if e[3] > 0), key=lambda e: (-e[key], e[1]))[:q.limit]
        return {"range": r.describe(), "ranked_by": q.by, "currency": business["currency"],
                "items": [{"rank": n, "sku": e[0], "name": e[1], "category": e[2], "units": e[3],
                           "revenue": fmt(e[4])} for n, e in enumerate(ranked, 1)]}
