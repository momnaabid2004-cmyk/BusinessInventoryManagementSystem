export type Role = "admin" | "manager" | "staff";
export interface User { id: number; username: string; role: Role; full_name?: string; is_active?: boolean }
export interface Page<T> { items: T[]; total: number; page: number; page_size: number }

export interface Product {
  id: number; name: string; sku: string; barcode: string | null; category: string; unit: string;
  selling_price: string; cost_price?: string; stock: number; reorder_level: number;
  stock_status: "in_stock" | "low_stock" | "out_of_stock"; is_active: boolean;
  description?: string; stock_value_at_cost?: string; preferred_supplier?: string | null;
  preferred_supplier_id?: number | null; suggested_order_quantity?: number; quantity_on_order?: number;
  suppliers?: { supplier_id: number; name: string; is_preferred: boolean; supplier_cost: string | null }[];
}
export interface Category { id: number; name: string; product_count: number }
export interface Movement {
  id: number; sku: string; product: string; type: string; quantity_change: number; stock_after: number;
  reason: string; reference: string | null; user: string; at: string;
}
export interface SaleItem {
  sale_item_id: number; sku: string; name: string; quantity: number; returned_quantity: number;
  unit_price: string; discount: string; line_total: string;
}
export interface Sale {
  sale_id: number; status: string; currency: string; local_time: string; cashier: string; items: SaleItem[];
  subtotal: string; discount: string; tax: string; total: string; refunded: string;
  returns: { return_id: number; reason: string; refund: string; at: string }[];
}
export interface SaleRow { sale_id: number; local_time: string; status: string; items: string; total: string }
export interface SalesSummary {
  range: { start_date: string; end_date: string }; currency: string; transaction_count: number;
  units_sold: number; gross_sales: string; discounts: string; revenue: string; tax_collected: string;
  total_collected: string; average_order_value: string; cost_of_goods_sold?: string; gross_profit?: string;
  refunds_excluding_tax: string; basis: string; daily?: { date: string; revenue: string }[];
}
export interface TopProduct { rank: number; sku: string; name: string; category: string; units: number; revenue: string }
export interface InventorySummary {
  total_products: number; total_units: number; low_stock_count: number; out_of_stock_count: number;
  stock_value_at_cost?: string; currency?: string;
  categories: { category: string; products: number; units: number; stock_value_at_cost?: string }[];
}
export interface Dashboard {
  settings: Settings; inventory: InventorySummary; today: SalesSummary; period: SalesSummary;
  top_products: TopProduct[]; recent_sales: SaleRow[]; recent_movements: Movement[]; restock: Product[];
  purchasing?: { supplier_count: number; orders_by_status: Record<string, number> };
}
export interface Supplier {
  id: number; name: string; contact_person: string; phone: string; email: string; address: string; is_active: boolean;
}
export interface SupplierDetail extends Supplier {
  products: { sku: string; name: string; is_preferred: boolean; supplier_cost: string | null }[];
  purchase_history: { purchase_order_id: number; status: string; created_at: string; total: string; items: string }[];
}
export interface PurchaseOrder {
  purchase_order_id: number; supplier_id: number; supplier: string; status: string; notes: string;
  created_at: string; total: string;
  items: { sku: string; name: string; quantity: number; received_quantity: number; unit_cost: string; line_total: string }[];
}
export interface Settings {
  business_name: string; currency: string; timezone: string; tax_rate_percent: string; allow_backorder: boolean;
}
export interface Confirmation {
  confirmation_id: string; action: string; title: string; status: string;
  preview: Record<string, unknown>; result: Record<string, unknown> | null; expires_at: string;
}
export type Block =
  | { type: "table"; title: string; columns: string[]; rows: Record<string, unknown>[] }
  | { type: "stats"; title: string; stats: Record<string, unknown> };
export type ChatEvent =
  | { type: "activity"; label: string }
  | { type: "final"; reply: string; blocks: Block[]; confirmations: Confirmation[] }
  | { type: "error"; error: { code: string; message: string } };
