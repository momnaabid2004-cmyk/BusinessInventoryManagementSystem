import { useState } from "react";
import { useAuth } from "../../app/auth";
import { Form, Load, Modal, PageHeader, Pager, Table, formatTime, label } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Movement } from "../../types";

const TYPES = ["opening", "purchase", "sale", "adjustment", "return", "writeoff", "reversal"];

export function MovementsPage() {
  const { can } = useAuth();
  const [type, setType] = useState("");
  const [sku, setSku] = useState("");
  const [page, setPage] = useState(1);
  const [reversing, setReversing] = useState<Movement | null>(null);
  const state = useApi(() => api.movements({ movement_type: type, sku, page }), [type, sku, page]);
  return (
    <>
      <PageHeader title="Stock movements" />
      <div className="mb-3 flex gap-2">
        <input aria-label="Exact SKU" placeholder="Exact SKU (optional)" value={sku} onChange={(e) => { setSku(e.target.value.trim()); setPage(1); }} />
        <select aria-label="Type" value={type} onChange={(e) => { setType(e.target.value); setPage(1); }}>
          <option value="">All types</option>{TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
        </select>
      </div>
      <Load state={state}>{(data) => (
        <>
          <Table rows={data.items} rowKey={(m) => m.id} columns={[
            { header: "Time", cell: (m) => formatTime(m.at) }, { header: "Product", cell: (m) => `${m.product} (${m.sku})` },
            { header: "Type", cell: (m) => label(m.type) }, { header: "Change", cell: (m) => (m.quantity_change > 0 ? `+${m.quantity_change}` : m.quantity_change), right: true },
            { header: "Stock after", cell: (m) => m.stock_after, right: true }, { header: "Reason", cell: (m) => m.reason }, { header: "User", cell: (m) => m.user },
            { header: "", cell: (m) => can("inventory:write") && ["adjustment", "writeoff", "opening"].includes(m.type) && <button className="link" onClick={() => setReversing(m)}>Reverse</button> },
          ]} />
          <Pager page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      )}</Load>
      {reversing && (
        <Modal title={`Reverse entry #${reversing.id}`} onClose={() => setReversing(null)}>
          <Form submit="Reverse" confirmText="Post an opposite stock entry?" fields={[{ name: "reason", label: "Reason", required: true }]}
            onSubmit={async (v, key) => { await api.reverseMovement(reversing.id, String(v.reason), key); setReversing(null); state.reload(); }} />
        </Modal>
      )}
    </>
  );
}
