import { useState, type FormEvent } from "react";
import { LineItems, emptyLine } from "../../components/LineItems";
import { ErrorBox } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { Sale } from "../../types";

export function NewSale({ onDone }: { onDone: (sale: Sale) => void }) {
  const products = useApi(() => api.products({ page_size: 100 }), []);
  const [lines, setLines] = useState([emptyLine()]);
  const [discount, setDiscount] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [attempt, setAttempt] = useState<{ body: string; key: string } | null>(null);

  const price = (sku: string) => Number(products.data?.items.find((p) => p.sku === sku)?.selling_price ?? 0);
  const estimate = lines.reduce((sum, l) => sum + Math.round(price(l.sku) * 100) * Number(l.quantity || 0) - Math.round(Number(l.extra || 0) * 100), 0) - Math.round(Number(discount || 0) * 100);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!window.confirm("Record this sale and deduct stock?")) return;
    const payload = { items: lines.map((l) => ({ sku: l.sku, quantity: Number(l.quantity), discount: l.extra || "0" })), discount: discount || "0" };
    // Resubmitting the same sale after a network error reuses the key, so it is recorded once.
    const body = JSON.stringify(payload);
    const key = attempt?.body === body ? attempt.key : crypto.randomUUID();
    setAttempt({ body, key });
    setBusy(true); setError("");
    try { onDone(await api.createSale(payload, key)); }
    catch (e) { setError((e as Error).message); }
    setBusy(false);
  };

  return (
    <form onSubmit={submit} className="space-y-3">
      <LineItems lines={lines} onChange={setLines} extraLabel="Discount"
        options={products.data?.items.map((p) => ({ value: p.sku, label: `${p.name} — ${p.selling_price} (${p.stock} left)` })) ?? []} />
      <label className="block text-sm font-medium">Sale discount<input className="mt-1" type="number" min={0} step="0.01" value={discount} onChange={(e) => setDiscount(e.target.value)} /></label>
      <p className="text-sm text-slate-600">Estimated total before tax: <b>{(estimate / 100).toFixed(2)}</b> (the server calculates the final amount)</p>
      {(error || products.error) && <ErrorBox message={error || products.error} />}
      <button className="btn" disabled={busy}>{busy ? "Recording…" : "Record sale"}</button>
    </form>
  );
}
