from app.core.security import Perm
from app.mcp.registry import ToolSpec, register
from app.modules.actions.service import propose
from app.modules.purchasing import service
from app.modules.purchasing.schemas import PurchaseOrderCreate, PurchaseOrderRef, ReceiveOrder
from app.modules.suppliers import service as suppliers

register(ToolSpec(
    "search_suppliers", "Find suppliers by name, contact, phone or email.", suppliers.SupplierSearch,
    suppliers.search_suppliers, Perm.SUPPLIERS_READ, "Searching suppliers"))
register(ToolSpec(
    "get_supplier_details", "Supplier contact details, supplied products and purchase history.",
    suppliers.SupplierRef, lambda a, q: suppliers.supplier_details(a, q.supplier_id), Perm.SUPPLIERS_READ,
    "Opening supplier record"))
register(ToolSpec(
    "create_purchase_order",
    "Create a DRAFT purchase order for one supplier. It is not sent and stock does not change; the user "
    "reviews and submits it on the Purchase Orders page.",
    PurchaseOrderCreate, service.create_order, Perm.PURCHASES_WRITE, "Drafting purchase order", kind="draft"))
register(ToolSpec(
    "get_purchase_order", "Status and items of one purchase order.", PurchaseOrderRef,
    lambda a, q: service.get_order(a, q.purchase_order_id), Perm.PURCHASES_READ, "Opening purchase order"))
register(ToolSpec(
    "receive_purchase_order",
    "PREVIEW receiving goods for an ordered purchase order (all outstanding items, or a partial list). Stock "
    "changes only after the user confirms.",
    ReceiveOrder, lambda a, q: propose(a, "receive_purchase_order", q), Perm.PURCHASES_WRITE,
    "Preparing goods receipt", kind="confirm"))
