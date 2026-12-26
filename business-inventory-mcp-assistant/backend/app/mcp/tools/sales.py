from app.core.security import Perm
from app.mcp.registry import ToolSpec, register
from app.modules.actions.service import propose
from app.modules.returns.schemas import ReturnCreate
from app.modules.sales import service
from app.modules.sales.schemas import (SaleCreate, SaleRef, SaleSearch, SummaryQuery, TopProductsQuery)

register(ToolSpec(
    "record_sale",
    "PREVIEW a sale with one or more items (prices, tax and stock are validated). Nothing is recorded until "
    "the user presses Confirm.",
    SaleCreate, lambda a, q: propose(a, "record_sale", q), Perm.SALES_CREATE, "Preparing the sale",
    kind="confirm"))
register(ToolSpec(
    "get_sale_details", "One sale with its items and returns.", SaleRef,
    lambda a, q: service.get_sale(a, q.sale_id), Perm.SALES_READ, "Opening the sale"))
register(ToolSpec(
    "search_sales", "Sales history filtered by date range (default last 30 days) and product.",
    SaleSearch, service.search_sales, Perm.SALES_READ, "Searching sales"))
register(ToolSpec(
    "generate_sales_summary",
    "Revenue, transactions, units, average order value and (managers) cost and gross profit for a date range, "
    "optionally for one category. Default range: last 7 days.",
    SummaryQuery, service.sales_summary, Perm.SALES_READ, "Calculating sales totals"))
register(ToolSpec(
    "get_top_selling_products", "Best sellers by units or revenue for a date range (default this month).",
    TopProductsQuery, service.top_products, Perm.SALES_READ, "Ranking top products"))
register(ToolSpec(
    "record_return",
    "PREVIEW a customer return for items of a sale. restock=false for damaged goods. Nothing changes until "
    "the user confirms. A reason is required.",
    ReturnCreate, lambda a, q: propose(a, "record_return", q), Perm.RETURNS_WRITE, "Preparing the return",
    kind="confirm"))
