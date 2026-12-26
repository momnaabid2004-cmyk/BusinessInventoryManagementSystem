from app.core.security import Perm
from app.mcp.registry import ToolSpec, register
from app.modules.actions.service import propose
from app.modules.inventory import service
from app.modules.inventory.schemas import InventoryFilter, MovementFilter, StockAdjustment
from app.modules.products.schemas import ProductRef
from app.schemas.common import Input, PageQuery, Query


class RestockQuery(PageQuery):
    category: Query | None = None


def _filtered(status):
    return lambda actor, q: service.list_inventory(actor, InventoryFilter(status=status, **q.model_dump()))


register(ToolSpec(
    "check_stock", "Current stock quantity of one product (by product_id or SKU/barcode).",
    ProductRef, lambda a, q: service.check_stock(a, q.product_id, q.sku), Perm.INVENTORY_READ, "Checking stock"))
register(ToolSpec(
    "get_inventory_summary",
    "Totals: products, units, low/out-of-stock counts, per-category breakdown and (managers) stock value at cost.",
    Input, lambda a, _: service.inventory_summary(a), Perm.INVENTORY_READ, "Checking inventory"))
register(ToolSpec(
    "get_low_stock_products",
    "Products needing restock (at or below reorder level, including out of stock). For managers also returns "
    "preferred_supplier_id, quantity_on_order and suggested_order_quantity.",
    RestockQuery, _filtered("needs_restock"), Perm.INVENTORY_READ, "Finding products to restock"))
register(ToolSpec(
    "get_out_of_stock_products", "Products with no stock left.",
    RestockQuery, _filtered("out_of_stock"), Perm.INVENTORY_READ, "Finding out-of-stock products"))
register(ToolSpec(
    "get_stock_movements", "Stock ledger history, newest first, filterable by product, type and date.",
    MovementFilter, service.stock_movements, Perm.INVENTORY_READ, "Reading stock history"))
register(ToolSpec(
    "adjust_stock",
    "PREVIEW a manual stock adjustment or damaged/expired write-off. Nothing changes until the user confirms. "
    "A reason is required.",
    StockAdjustment, lambda a, q: propose(a, "adjust_stock", q), Perm.INVENTORY_WRITE,
    "Preparing stock adjustment", kind="confirm"))
