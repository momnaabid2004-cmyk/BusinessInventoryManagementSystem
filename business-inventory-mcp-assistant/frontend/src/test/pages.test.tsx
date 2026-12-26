import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Shell } from "../app/App";
import { LoginPage } from "../features/auth/LoginPage";
import { InventoryPage } from "../features/inventory/InventoryPage";
import { ProductsPage } from "../features/products/ProductsPage";
import { ReceiveForm } from "../features/purchasing/PurchaseOrdersPage";
import { api } from "../services/api";
import type { Dashboard, Product, PurchaseOrder, SalesSummary } from "../types";
import { renderApp } from "./utils";

const product: Product = {
  id: 1, name: "Apple Juice", sku: "APPLE", barcode: null, category: "Beverages", unit: "piece",
  selling_price: "10.50", stock: 2, reorder_level: 4, stock_status: "low_stock", is_active: true,
};
const page = <T,>(items: T[]) => ({ items, total: items.length, page: 1, page_size: 20 });
const sales: SalesSummary = {
  range: { start_date: "2026-01-01", end_date: "2026-01-07" }, currency: "PKR", transaction_count: 0, units_sold: 0,
  gross_sales: "0.00", discounts: "0.00", revenue: "0.00", tax_collected: "0.00", total_collected: "0.00",
  average_order_value: "0.00", refunds_excluding_tax: "0.00", basis: "", daily: [],
};
const dashboard: Dashboard = {
  settings: { business_name: "S", currency: "PKR", timezone: "UTC", tax_rate_percent: "0.00", allow_backorder: false },
  inventory: { total_products: 3, total_units: 9, low_stock_count: 1, out_of_stock_count: 0, categories: [] },
  today: sales, period: sales, top_products: [], recent_sales: [], recent_movements: [], restock: [product],
};

test("dashboard shows figures and clear empty states", async () => {
  vi.spyOn(api, "dashboard").mockResolvedValue(dashboard);
  renderApp(<Shell />);
  expect(await screen.findByText("Units in stock")).toBeInTheDocument();
  expect(screen.getAllByText("No sales in this period.").length).toBeGreaterThan(0);
  expect(screen.getByRole("cell", { name: "Apple Juice" })).toBeInTheDocument();
});

test("navigation follows permissions", async () => {
  vi.spyOn(api, "dashboard").mockResolvedValue(dashboard);
  renderApp(<Shell />, ["products:read", "inventory:read", "sales:read", "sales:create"]);
  const nav = screen.getByRole("navigation");
  expect(within(nav).getByText("Sales")).toBeInTheDocument();
  expect(within(nav).queryByText("Suppliers")).not.toBeInTheDocument();
  expect(within(nav).queryByText("Reports")).not.toBeInTheDocument();
});

test("products page lists data and hides editing from staff", async () => {
  vi.spyOn(api, "products").mockResolvedValue(page([product]));
  vi.spyOn(api, "categories").mockResolvedValue([]);
  renderApp(<ProductsPage />, ["products:read"]);
  expect(await screen.findByRole("button", { name: "Apple Juice" })).toBeInTheDocument();
  expect(screen.getByText("Low stock")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Add product" })).not.toBeInTheDocument();
});

test("inventory shows loading, then an error with retry", async () => {
  vi.spyOn(api, "inventorySummary").mockRejectedValue(new Error("x"));
  const load = vi.spyOn(api, "inventory").mockRejectedValueOnce(new Error("Database is busy")).mockResolvedValue(page([product]));
  renderApp(<InventoryPage />);
  expect(screen.getByRole("status")).toHaveTextContent("Loading");
  expect(await screen.findByRole("alert")).toHaveTextContent("Database is busy");
  await userEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByRole("cell", { name: "Apple Juice" })).toBeInTheDocument();
  expect(load).toHaveBeenCalledTimes(2);
});

test("receiving goods asks for confirmation first", async () => {
  const receive = vi.spyOn(api, "receiveOrder").mockResolvedValue({});
  const confirm = vi.fn().mockReturnValueOnce(false).mockReturnValue(true);
  vi.stubGlobal("confirm", confirm);
  const order: PurchaseOrder = {
    purchase_order_id: 4, supplier_id: 1, supplier: "Acme", status: "ordered", notes: "", created_at: "", total: "1.00",
    items: [{ sku: "APPLE", name: "Apple Juice", quantity: 5, received_quantity: 2, unit_cost: "1", line_total: "5" }],
  };
  renderApp(<ReceiveForm order={order} onDone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Receive goods" }));
  expect(receive).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Receive goods" }));
  expect(receive).toHaveBeenCalledWith(4, [{ sku: "APPLE", quantity: 3 }], expect.any(String));
});

test("login page renders", () => {
  renderApp(<LoginPage />);
  expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
});
