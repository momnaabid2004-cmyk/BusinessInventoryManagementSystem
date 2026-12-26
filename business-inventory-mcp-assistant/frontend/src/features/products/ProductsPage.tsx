import { useState } from "react";
import { useAuth } from "../../app/auth";
import { Badge, Form, Load, Modal, PageHeader, Pager, Table, label, type FieldSpec } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Product } from "../../types";

const UNITS = ["piece", "kg", "g", "litre", "ml", "pack", "box", "dozen", "metre"];

function fields(p?: Product): FieldSpec[] {
  return [
    { name: "name", label: "Name", required: true, initial: p?.name },
    { name: "sku", label: "SKU", required: true, initial: p?.sku },
    { name: "barcode", label: "Barcode (optional)", initial: p?.barcode ?? "" },
    { name: "category", label: "Category", required: true, initial: p?.category },
    { name: "unit", label: "Unit", type: "select", options: UNITS, required: true, initial: p?.unit ?? "piece" },
    { name: "cost_price", label: "Cost price", type: "number", step: "0.01", min: 0, required: true, initial: p?.cost_price },
    { name: "selling_price", label: "Selling price", type: "number", step: "0.01", min: 0, required: true, initial: p?.selling_price },
    { name: "reorder_level", label: "Reorder level", type: "number", min: 0, initial: String(p?.reorder_level ?? 5) },
    { name: "description", label: "Description", initial: p?.description },
    p ? { name: "is_active", label: "Active", type: "checkbox", initial: p.is_active }
      : { name: "opening_stock", label: "Opening stock", type: "number", min: 0, initial: "0" },
  ];
}

export function ProductsPage() {
  const { can } = useAuth();
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [active, setActive] = useState("active");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Product | null>(null);
  const [editing, setEditing] = useState<Product | "new" | null>(null);
  const state = useApi(() => api.products({ query: search, category, active, page }), [search, category, active, page]);
  const categories = useApi(api.categories, [state.data]);

  const open = async (id: number) => setSelected(await api.product(id));
  const save = async (values: Record<string, string | boolean>) => {
    if (editing === "new") await api.createProduct({ ...values, barcode: values.barcode || null });
    else await api.updateProduct(editing!.id, values);
    setEditing(null); setSelected(null); state.reload();
  };

  return (
    <>
      <PageHeader title="Products">
        {can("products:write") && <button className="btn" onClick={() => setEditing("new")}>Add product</button>}
      </PageHeader>
      <div className="mb-3 grid gap-2 sm:grid-cols-3">
        <input aria-label="Search products" placeholder="Name, SKU, barcode or keyword" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select aria-label="Category" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
          <option value="">All categories</option>
          {categories.data?.map((c) => <option key={c.id} value={c.name}>{c.name} ({c.product_count})</option>)}
        </select>
        <select aria-label="Active status" value={active} onChange={(e) => { setActive(e.target.value); setPage(1); }}>
          <option value="active">Active</option><option value="inactive">Inactive</option><option value="all">All</option>
        </select>
      </div>
      <Load state={state}>{(data) => (
        <>
          <Table rows={data.items} rowKey={(p) => p.id} columns={[
            { header: "Product", cell: (p) => <button className="link" onClick={() => open(p.id)}>{p.name}</button> },
            { header: "SKU", cell: (p) => p.sku }, { header: "Category", cell: (p) => p.category },
            { header: "Price", cell: (p) => p.selling_price, right: true }, { header: "Stock", cell: (p) => `${p.stock} ${p.unit}`, right: true },
            { header: "Status", cell: (p) => <Badge value={p.is_active ? p.stock_status : "inactive"} /> },
          ]} />
          <Pager page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      )}</Load>
      {selected && !editing && (
        <Modal title={selected.name} onClose={() => setSelected(null)}>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            {(["sku", "barcode", "category", "unit", "selling_price", "cost_price", "stock", "reorder_level", "description"] as const)
              .filter((k) => selected[k] !== undefined)
              .map((k) => <div key={k}><dt className="text-slate-500">{label(k)}</dt><dd className="font-medium">{String(selected[k] || "—")}</dd></div>)}
          </dl>
          {selected.suppliers && (
            <p className="mt-3 text-sm"><b>Suppliers:</b> {selected.suppliers.map((s) => `${s.name}${s.is_preferred ? " (preferred)" : ""}`).join(", ") || "none linked"}</p>
          )}
          {can("products:write") && <button className="btn mt-3" onClick={() => setEditing(selected)}>Edit</button>}
        </Modal>
      )}
      {editing && (
        <Modal title={editing === "new" ? "Add product" : `Edit ${editing.name}`} onClose={() => setEditing(null)}>
          <Form fields={fields(editing === "new" ? undefined : editing)} submit="Save product" onSubmit={save} />
        </Modal>
      )}
    </>
  );
}
