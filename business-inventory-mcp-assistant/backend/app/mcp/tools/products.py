from app.core.security import Perm
from app.mcp.registry import ToolSpec, register
from app.modules.products import service
from app.modules.products.schemas import ProductRef, ProductSearch
from app.schemas.common import Input

register(ToolSpec(
    "search_products",
    "Search products by name, SKU, barcode, category or keyword. Returns price and stock. Paginated.",
    ProductSearch, service.search_products, Perm.PRODUCTS_READ, "Searching products"))
register(ToolSpec(
    "get_product_details",
    "Full details of one product (by product_id or SKU/barcode), including its suppliers if permitted.",
    ProductRef, service.product_details, Perm.PRODUCTS_READ, "Looking up product details"))
register(ToolSpec(
    "list_categories", "All product categories with product counts.", Input,
    lambda actor, _: service.list_categories(actor), Perm.PRODUCTS_READ, "Listing categories"))
