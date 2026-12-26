import { useState } from "react";
import { useAuth } from "../../app/auth";
import { Badge, Form, Load, Modal, PageHeader, Pager, Table, type FieldSpec } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Supplier } from "../../types";

const fields = (s?: Supplier): FieldSpec[] => [
  { name: "name", label: "Name", required: true, initial: s?.name },
  { name: "contact_person", label: "Contact person", initial: s?.contact_person },
  { name: "phone", label: "Phone", initial: s?.phone },
  { name: "email", label: "Email", type: "email", initial: s?.email },
  { name: "address", label: "Address", initial: s?.address },
  ...(s ? [{ name: "is_active", label: "Active", type: "checkbox" as const, initial: s.is_active }] : []),
];

function Details({ id, onEdit }: { id: number; onEdit: (s: Supplier) => void }) {
  const { can } = useAuth();
  const state = useApi(() => api.supplier(id), [id]);
  const products = useApi(async () => (can("suppliers:write") ? (await api.products({ page_size: 100 })).items : []), []);
  return (
    <Load state={state}>{(s) => (
      <div className="space-y-3 text-sm">
        <p>{[s.contact_person, s.phone, s.email, s.address].filter(Boolean).join(" · ") || "No contact details"}</p>
        {can("suppliers:write") && <button className="btn-ghost" onClick={() => onEdit(s)}>Edit supplier</button>}
        <h3 className="font-semibold">Products supplied</h3>
        <Table rows={s.products} rowKey={(p) => p.sku} empty="No products linked." columns={[
          { header: "Product", cell: (p) => p.name }, { header: "SKU", cell: (p) => p.sku },
          { header: "Supplier cost", cell: (p) => p.supplier_cost ?? "—", right: true }, { header: "Preferred", cell: (p) => (p.is_preferred ? "Yes" : "") }]} />
        {can("suppliers:write") && (
          <Form submit="Link product" fields={[
            { name: "sku", label: "Product", type: "select", required: true, options: products.data?.map((p) => ({ value: p.sku, label: p.name })) ?? [] },
            { name: "supplier_cost", label: "Supplier cost (optional)", type: "number", step: "0.01", min: 0 },
            { name: "is_preferred", label: "Preferred supplier", type: "checkbox" }]}
            onSubmit={async (v) => { await api.linkProduct(id, { ...v, supplier_cost: v.supplier_cost || null }); state.reload(); }} />
        )}
        <h3 className="font-semibold">Purchase history</h3>
        <Table rows={s.purchase_history} rowKey={(o) => o.purchase_order_id} empty="No purchase orders yet." columns={[
          { header: "PO", cell: (o) => `#${o.purchase_order_id}` }, { header: "Items", cell: (o) => o.items },
          { header: "Total", cell: (o) => o.total, right: true }, { header: "Status", cell: (o) => <Badge value={o.status} /> }]} />
      </div>
    )}</Load>
  );
}

export function SuppliersPage() {
  const { can } = useAuth();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<Supplier | null>(null);
  const [editing, setEditing] = useState<Supplier | "new" | null>(null);
  const state = useApi(() => api.suppliers({ query: search, page }), [search, page]);
  return (
    <>
      <PageHeader title="Suppliers">{can("suppliers:write") && <button className="btn" onClick={() => setEditing("new")}>Add supplier</button>}</PageHeader>
      <input className="mb-3" aria-label="Search suppliers" placeholder="Search suppliers" value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
      <Load state={state}>{(data) => (
        <>
          <Table rows={data.items} rowKey={(s) => s.id} columns={[
            { header: "Supplier", cell: (s) => <button className="link" onClick={() => setOpen(s)}>{s.name}</button> },
            { header: "Contact", cell: (s) => s.contact_person }, { header: "Phone", cell: (s) => s.phone },
            { header: "Status", cell: (s) => <Badge value={s.is_active ? "active" : "inactive"} /> }]} />
          <Pager page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      )}</Load>
      {open && !editing && <Modal title={open.name} onClose={() => setOpen(null)}><Details id={open.id} onEdit={setEditing} /></Modal>}
      {editing && (
        <Modal title={editing === "new" ? "Add supplier" : "Edit supplier"} onClose={() => setEditing(null)}>
          <Form submit="Save supplier" fields={fields(editing === "new" ? undefined : editing)}
            onSubmit={async (v) => {
              if (editing === "new") await api.createSupplier(v); else await api.updateSupplier(editing.id, v);
              setEditing(null); setOpen(null); state.reload();
            }} />
        </Modal>
      )}
    </>
  );
}
