import { useState, type FormEvent } from "react";
import { useAuth } from "../../app/auth";
import { Badge, ErrorBox, Load, Modal, PageHeader, Pager, Table, label } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { PurchaseOrder } from "../../types";
import { NewOrder } from "./NewOrder";

const STATUSES = ["draft", "ordered", "partially_received", "received", "cancelled"];

export function ReceiveForm({ order, onDone }: { order: PurchaseOrder; onDone: () => void }) {
  const outstanding = order.items.filter((i) => i.received_quantity < i.quantity);
  const [quantities, setQuantities] = useState<Record<string, string>>(() =>
    Object.fromEntries(outstanding.map((i) => [i.sku, String(i.quantity - i.received_quantity)])));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(() => crypto.randomUUID());
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const items = Object.entries(quantities).map(([sku, q]) => ({ sku, quantity: Number(q) })).filter((i) => i.quantity > 0);
    if (!items.length) return setError("Enter a quantity for at least one item.");
    if (!window.confirm("Add these goods to stock?")) return;
    setBusy(true); setError("");
    try { await api.receiveOrder(order.purchase_order_id, items, key); onDone(); }
    catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  return (
    <form onSubmit={submit} className="space-y-2">
      {outstanding.map((i) => (
        <label key={i.sku} className="grid grid-cols-[1fr_7rem] items-center gap-2 text-sm">
          <span>{i.name} ({i.quantity - i.received_quantity} outstanding)</span>
          <input type="number" min={0} max={i.quantity - i.received_quantity} step={1} value={quantities[i.sku]}
            onChange={(e) => { setQuantities({ ...quantities, [i.sku]: e.target.value }); setKey(crypto.randomUUID()); }} />
        </label>
      ))}
      {error && <ErrorBox message={error} />}
      <button className="btn" disabled={busy}>Receive goods</button>
    </form>
  );
}

export function PurchaseOrdersPage() {
  const { can } = useAuth();
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [receiving, setReceiving] = useState<PurchaseOrder | null>(null);
  const [error, setError] = useState("");
  const state = useApi(() => api.orders({ status, page }), [status, page]);
  const act = async (id: number, action: "submit" | "cancel") => {
    if (!window.confirm(`${label(action)} purchase order #${id}?`)) return;
    setError("");
    try { await api.orderAction(id, action); state.reload(); }
    catch (e) { setError((e as Error).message); }
  };
  return (
    <>
      <PageHeader title="Purchase orders">
        <select aria-label="Status" className="!w-48" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </select>
        {can("purchases:write") && <button className="btn" onClick={() => setCreating(true)}>New order</button>}
      </PageHeader>
      {error && <ErrorBox message={error} />}
      <Load state={state}>{(data) => (
        <>
          <Table rows={data.items} rowKey={(o) => o.purchase_order_id} columns={[
            { header: "PO", cell: (o) => `#${o.purchase_order_id}` }, { header: "Supplier", cell: (o) => o.supplier },
            { header: "Items", cell: (o) => <ul>{o.items.map((i) => <li key={i.sku}>{i.name}: {i.received_quantity}/{i.quantity} received @ {i.unit_cost}</li>)}</ul> },
            { header: "Total", cell: (o) => o.total, right: true }, { header: "Status", cell: (o) => <Badge value={o.status} /> },
            { header: "Actions", cell: (o) => can("purchases:write") && (
              <div className="flex gap-2 whitespace-nowrap">
                {o.status === "draft" && <button className="link" onClick={() => act(o.purchase_order_id, "submit")}>Submit</button>}
                {["ordered", "partially_received"].includes(o.status) && <button className="link" onClick={() => setReceiving(o)}>Receive</button>}
                {["draft", "ordered", "partially_received"].includes(o.status) && <button className="link !text-rose-700" onClick={() => act(o.purchase_order_id, "cancel")}>Cancel</button>}
              </div>) },
          ]} />
          <Pager page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      )}</Load>
      {creating && <Modal title="New draft purchase order" onClose={() => setCreating(false)}><NewOrder onDone={() => { setCreating(false); state.reload(); }} /></Modal>}
      {receiving && <Modal title={`Receive PO #${receiving.purchase_order_id}`} onClose={() => setReceiving(null)}><ReceiveForm order={receiving} onDone={() => { setReceiving(null); state.reload(); }} /></Modal>}
    </>
  );
}
