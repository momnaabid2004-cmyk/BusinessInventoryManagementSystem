import { useState } from "react";
import { ErrorBox, label } from "../../components/ui";
import { api } from "../../services/api";
import type { Confirmation } from "../../types";

type Row = Record<string, unknown>;

/** Shows exactly what will change; nothing is written until Confirm is pressed. */
export function ConfirmationCard({ action, conversationId }: { action: Confirmation; conversationId: string }) {
  const [state, setState] = useState<"pending" | "busy" | "executed" | "cancelled" | "failed">("pending");
  const [message, setMessage] = useState("");
  const [result, setResult] = useState<Row | null>(null);
  const preview = action.preview;
  const items = (preview.items ?? preview.received ?? (preview.sale as Row | undefined)?.items) as Row[] | undefined;
  const facts = Object.entries(preview).filter(([k, v]) =>
    ["string", "number"].includes(typeof v) && v !== "" && !["cashier", "status", "currency", "movement_id", "refunded"].includes(k));

  const run = async (confirm: boolean) => {
    setState("busy");
    setMessage("");
    try {
      const call = confirm ? api.confirm : api.cancelConfirmation;
      const view = await call(action.confirmation_id, conversationId);
      setResult(view.result);
      setState(confirm ? "executed" : "cancelled");
    } catch (e) {
      setMessage((e as Error).message);
      // A network failure leaves the request pending; pressing Confirm again is safe.
      setState((e as { status?: number }).status === 0 ? "pending" : "failed");
    }
  };

  return (
    <div className="card border-amber-300 bg-amber-50" aria-label={`Confirmation: ${action.title}`}>
      <p className="font-semibold">{action.title}: please check</p>
      <dl className="mt-1 flex flex-wrap gap-x-4 text-sm">
        {facts.map(([k, v]) => <div key={k}><dt className="inline text-slate-500">{label(k)}: </dt><dd className="inline font-medium">{String(v)}</dd></div>)}
      </dl>
      {items && (
        <ul className="mt-2 list-disc pl-5 text-sm">
          {items.map((i, n) => <li key={n}>{String(i.name ?? i.sku)} × {String(i.quantity)}{i.line_total ? ` = ${i.line_total}` : ""}</li>)}
        </ul>
      )}
      {message && <div className="mt-2"><ErrorBox message={message} /></div>}
      {state === "executed" && <p className="mt-2 text-sm font-medium text-emerald-700">✔ Done{result?.sale_id && action.action === "record_sale" ? ` — sale #${result.sale_id}` : ""}</p>}
      {state === "cancelled" && <p className="mt-2 text-sm text-slate-600">Cancelled. Nothing was changed.</p>}
      {(state === "pending" || state === "busy") && (
        <div className="mt-3 flex gap-2">
          <button className="btn" disabled={state === "busy"} onClick={() => run(true)}>Confirm</button>
          <button className="btn-ghost" disabled={state === "busy"} onClick={() => run(false)}>Cancel</button>
        </div>
      )}
    </div>
  );
}
