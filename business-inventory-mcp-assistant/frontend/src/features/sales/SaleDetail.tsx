import { useState } from "react";
import { useAuth } from "../../app/auth";
import { Badge, Form, Load, Table } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";

export function SaleDetail({ id, onChanged }: { id: number; onChanged: () => void }) {
  const { can } = useAuth();
  const state = useApi(() => api.sale(id), [id]);
  const [mode, setMode] = useState<"return" | "cancel" | null>(null);
  const done = () => { setMode(null); state.reload(); onChanged(); };
  return (
    <Load state={state}>{(sale) => (
      <div className="space-y-3 text-sm">
        <p>{sale.local_time} · cashier {sale.cashier} · <Badge value={sale.status} /></p>
        <Table rows={sale.items} rowKey={(i) => i.sale_item_id} columns={[
          { header: "Item", cell: (i) => i.name }, { header: "Qty", cell: (i) => i.quantity, right: true },
          { header: "Returned", cell: (i) => i.returned_quantity, right: true }, { header: "Unit price", cell: (i) => i.unit_price, right: true },
          { header: "Discount", cell: (i) => i.discount, right: true }, { header: "Line total", cell: (i) => i.line_total, right: true }]} />
        <p className="text-right">Subtotal {sale.subtotal} − discount {sale.discount} + tax {sale.tax} = <b>{sale.currency} {sale.total}</b></p>
        {sale.returns.map((r) => <p key={r.return_id} className="text-rose-700">Return #{r.return_id}: refunded {r.refund} ({r.reason})</p>)}
        {can("returns:write") && !["cancelled", "returned"].includes(sale.status) && !mode && (
          <div className="flex gap-2">
            <button className="btn-ghost" onClick={() => setMode("return")}>Return items</button>
            <button className="btn-danger" onClick={() => setMode("cancel")}>Cancel sale</button>
          </div>
        )}
        {mode === "cancel" && (
          <Form submit="Cancel sale and restock" confirmText="Cancel the whole sale and put the items back in stock?"
            fields={[{ name: "reason", label: "Reason", required: true }]}
            onSubmit={async (v, key) => { await api.cancelSale(id, String(v.reason), key); done(); }} />
        )}
        {mode === "return" && (
          <Form submit="Record return" confirmText="Record this return and refund?"
            fields={[
              { name: "sku", label: "Item", type: "select", required: true, options: sale.items.filter((i) => i.returned_quantity < i.quantity).map((i) => ({ value: i.sku, label: `${i.name} (${i.quantity - i.returned_quantity} returnable)` })) },
              { name: "quantity", label: "Quantity", type: "number", min: 1, required: true, initial: "1" },
              { name: "restock", label: "Resellable (put back in stock)", type: "checkbox", initial: true },
              { name: "reason", label: "Reason", required: true },
            ]}
            onSubmit={async (v, key) => {
              await api.createReturn({ sale_id: id, reason: v.reason, items: [{ sku: v.sku, quantity: Number(v.quantity), restock: v.restock }] }, key);
              done();
            }} />
        )}
      </div>
    )}</Load>
  );
}
