import { useState, type FormEvent } from "react";
import { LineItems, emptyLine } from "../../components/LineItems";
import { ErrorBox } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";

export function NewOrder({ onDone }: { onDone: () => void }) {
  const lists = useApi(async () => ({ suppliers: (await api.suppliers({ page_size: 100 })).items, products: (await api.products({ page_size: 100 })).items }), []);
  const [supplier, setSupplier] = useState("");
  const [lines, setLines] = useState([emptyLine()]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      await api.createOrder({ supplier_id: Number(supplier), items: lines.map((l) => ({ sku: l.sku, quantity: Number(l.quantity), unit_cost: l.extra || null })) });
      onDone();
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  return (
    <form onSubmit={submit} className="space-y-3">
      <select aria-label="Supplier" required value={supplier} onChange={(e) => setSupplier(e.target.value)}>
        <option value="">Select supplier…</option>
        {lists.data?.suppliers.filter((s) => s.is_active).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select>
      <LineItems lines={lines} onChange={setLines} extraLabel="Unit cost" options={lists.data?.products.map((p) => ({ value: p.sku, label: `${p.name} (${p.stock} in stock)` })) ?? []} />
      {(error || lists.error) && <ErrorBox message={error || lists.error} />}
      <button className="btn" disabled={busy}>Save draft</button>
    </form>
  );
}
