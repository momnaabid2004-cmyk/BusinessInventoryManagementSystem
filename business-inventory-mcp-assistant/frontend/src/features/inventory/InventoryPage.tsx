import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../../app/auth";
import { Badge, Form, Load, Modal, PageHeader, Pager, Stat, Table } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Product } from "../../types";

const FILTERS = [["all", "All"], ["needs_restock", "Needs restocking"], ["low_stock", "Low stock"], ["out_of_stock", "Out of stock"], ["in_stock", "In stock"]];

export function InventoryPage() {
  const { can } = useAuth();
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "all";
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [adjusting, setAdjusting] = useState<Product | null>(null);
  const state = useApi(() => api.inventory({ status, category, page }), [status, category, page]);
  const summary = useApi(api.inventorySummary, [state.data]);

  return (
    <>
      <PageHeader title="Inventory" />
      {summary.data && (
        <div className="mb-3 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Stat title="Units" value={summary.data.total_units} />
          <Stat title="Needs restocking" value={summary.data.low_stock_count} />
          <Stat title="Out of stock" value={summary.data.out_of_stock_count} />
          {summary.data.stock_value_at_cost !== undefined && <Stat title="Value at cost" value={`${summary.data.currency} ${summary.data.stock_value_at_cost}`} />}
        </div>
      )}
      <div className="mb-3 flex flex-wrap gap-2">
        {FILTERS.map(([value, text]) => (
          <button key={value} aria-pressed={status === value} className={status === value ? "btn" : "btn-ghost"} onClick={() => { setParams({ status: value }); setPage(1); }}>{text}</button>
        ))}
        <select aria-label="Category" className="!w-48" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">All categories</option>
          {summary.data?.categories.map((c) => <option key={c.category}>{c.category}</option>)}
        </select>
      </div>
      <Load state={state}>{(data) => (
        <>
          <Table rows={data.items} rowKey={(p) => p.id} columns={[
            { header: "Product", cell: (p) => p.name }, { header: "SKU", cell: (p) => p.sku },
            { header: "Stock", cell: (p) => p.stock, right: true }, { header: "Reorder level", cell: (p) => p.reorder_level, right: true },
            ...(can("reports:read") ? [{ header: "Value at cost", cell: (p: Product) => p.stock_value_at_cost, right: true }] : []),
            ...(can("purchases:read") ? [{ header: "On order", cell: (p: Product) => p.quantity_on_order, right: true }] : []),
            { header: "Status", cell: (p) => <Badge value={p.stock_status} /> },
            ...(can("inventory:write") ? [{ header: "", cell: (p: Product) => <button className="link" onClick={() => setAdjusting(p)}>Adjust</button> }] : []),
          ]} />
          <Pager page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      )}</Load>
      {adjusting && (
        <Modal title={`Adjust ${adjusting.name} (now ${adjusting.stock})`} onClose={() => setAdjusting(null)}>
          <Form submit="Apply adjustment" confirmText={`Change the stock of ${adjusting.name}? This is recorded in the audit log.`}
            fields={[
              { name: "kind", label: "Type", type: "select", options: [{ value: "adjustment", label: "Manual adjustment (+/−)" }, { value: "writeoff", label: "Damaged / expired write-off" }], required: true, initial: "adjustment" },
              { name: "quantity_change", label: "Quantity change (use − to remove)", type: "number", step: "1", required: true },
              { name: "reason", label: "Reason", required: true },
            ]}
            onSubmit={async (v, key) => { await api.adjust({ ...v, sku: adjusting.sku, quantity_change: Number(v.quantity_change) }, key); setAdjusting(null); state.reload(); }} />
        </Modal>
      )}
    </>
  );
}
