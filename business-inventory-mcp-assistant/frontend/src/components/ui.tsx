import { useState, type FormEvent, type ReactNode } from "react";

export const label = (key: string) => key.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-4 flex flex-wrap items-center justify-between gap-2">
      <h1 className="text-xl font-semibold">{title}</h1>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </header>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-center justify-between gap-3 rounded-lg border border-rose-300 bg-rose-50 p-3 text-sm text-rose-800">
      <span>{message}</span>
      {onRetry && <button className="btn-ghost" onClick={onRetry}>Retry</button>}
    </div>
  );
}

/** Standard loading / error wrapper around loaded data. */
export function Load<T>({ state, children }: {
  state: { data: T | null; error: string; loading: boolean; reload: () => void };
  children: (data: T) => ReactNode;
}) {
  if (state.error) return <ErrorBox message={state.error} onRetry={state.reload} />;
  if (!state.data) return <p role="status" className="p-4 text-sm text-slate-500">Loading…</p>;
  return <div className={state.loading ? "opacity-60" : ""}>{children(state.data)}</div>;
}

export interface Column<T> { header: string; cell: (row: T) => ReactNode; right?: boolean }

export function Table<T>({ rows, columns, empty = "No matching records.", rowKey }: {
  rows: T[]; columns: Column<T>[]; empty?: string; rowKey: (row: T, index: number) => string | number;
}) {
  if (!rows.length) return <p className="rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">{empty}</p>;
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-100 text-slate-600">
          <tr>{columns.map((c) => <th key={c.header} className={`px-3 py-2 font-medium whitespace-nowrap ${c.right ? "text-right" : ""}`}>{c.header}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={rowKey(row, i)} className="border-t border-slate-100">
              {columns.map((c) => <td key={c.header} className={`px-3 py-2 align-top ${c.right ? "text-right tabular-nums" : ""}`}>{c.cell(row)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pager({ page, pageSize, total, onPage }: { page: number; pageSize: number; total: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="mt-2 flex items-center justify-end gap-2 text-sm text-slate-600">
      <span>{total} record(s), page {page} of {pages}</span>
      <button className="btn-ghost" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</button>
      <button className="btn-ghost" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</button>
    </div>
  );
}

const BADGES: Record<string, string> = {
  in_stock: "bg-emerald-100 text-emerald-800", completed: "bg-emerald-100 text-emerald-800", received: "bg-emerald-100 text-emerald-800",
  low_stock: "bg-amber-100 text-amber-800", ordered: "bg-sky-100 text-sky-800", partially_received: "bg-amber-100 text-amber-800",
  partially_returned: "bg-amber-100 text-amber-800", out_of_stock: "bg-rose-100 text-rose-800", cancelled: "bg-rose-100 text-rose-800",
};
export const Badge = ({ value }: { value: string }) => (
  <span className={`rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ${BADGES[value] ?? "bg-slate-100 text-slate-700"}`}>{label(value)}</span>
);

export const Stat = ({ title, value, hint }: { title: string; value: ReactNode; hint?: string }) => (
  <div className="card">
    <p className="text-xs text-slate-500">{title}</p>
    <p className="mt-1 text-xl font-semibold tabular-nums">{value}</p>
    {hint && <p className="text-xs text-slate-400">{hint}</p>}
  </div>
);

export function BarChart({ data, empty = "No data for this period." }: { data: { label: string; value: number; text?: string }[]; empty?: string }) {
  const max = Math.max(0, ...data.map((d) => d.value));
  if (max <= 0) return <p className="p-4 text-center text-sm text-slate-500">{empty}</p>;
  return (
    <ul className="space-y-1.5">
      {data.map((d) => (
        <li key={d.label} className="grid grid-cols-[7rem_1fr_5.5rem] items-center gap-2 text-xs">
          <span className="truncate text-slate-600" title={d.label}>{d.label}</span>
          <span className="h-3 rounded bg-slate-100"><span className="block h-3 rounded bg-teal-600" style={{ width: `${Math.max(0, (d.value / max) * 100)}%` }} /></span>
          <span className="text-right tabular-nums">{d.text ?? d.value}</span>
        </li>
      ))}
    </ul>
  );
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="fixed inset-0 z-20 flex items-start justify-center overflow-y-auto bg-slate-900/40 p-4"
      onKeyDown={(e) => e.key === "Escape" && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className="card my-8 w-full max-w-2xl">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button className="btn-ghost" onClick={onClose} aria-label="Close">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export interface FieldSpec {
  name: string; label: string; type?: "text" | "number" | "password" | "select" | "checkbox" | "date" | "email";
  options?: string[] | { value: string; label: string }[]; required?: boolean; initial?: string | boolean;
  min?: number; step?: string;
}

/** Small declarative form. With `confirmText`, the user must confirm before it submits. */
export function Form({ fields, submit, onSubmit, confirmText }: {
  fields: FieldSpec[]; submit: string; confirmText?: string;
  onSubmit: (values: Record<string, string | boolean>, key: string) => Promise<unknown>;
}) {
  const [values, setValues] = useState<Record<string, string | boolean>>(() =>
    Object.fromEntries(fields.map((f) => [f.name, f.initial ?? (f.type === "checkbox" ? false : "")])));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [key, setKey] = useState(() => crypto.randomUUID());
  const set = (name: string, value: string | boolean) => {
    setValues((v) => ({ ...v, [name]: value }));
    setKey(crypto.randomUUID()); // changed input = a different request
  };
  const handle = async (event: FormEvent) => {
    event.preventDefault();
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(true);
    setError("");
    try { await onSubmit(values, key); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  };
  return (
    <form onSubmit={handle} className="grid gap-3 sm:grid-cols-2">
      {fields.map((f) => (
        <label key={f.name} className="text-sm font-medium text-slate-700">
          {f.label}
          {f.type === "select" ? (
            <select className="mt-1" value={String(values[f.name])} required={f.required} onChange={(e) => set(f.name, e.target.value)}>
              <option value="">Select…</option>
              {f.options!.map((o) => typeof o === "string"
                ? <option key={o} value={o}>{label(o)}</option>
                : <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          ) : f.type === "checkbox" ? (
            <input className="mt-2 block" type="checkbox" checked={Boolean(values[f.name])} onChange={(e) => set(f.name, e.target.checked)} />
          ) : (
            <input className="mt-1" type={f.type ?? "text"} min={f.min} step={f.step} required={f.required}
              value={String(values[f.name])} onChange={(e) => set(f.name, e.target.value)} />
          )}
        </label>
      ))}
      <div className="space-y-2 sm:col-span-2">
        {error && <ErrorBox message={error} />}
        <button className="btn" disabled={busy}>{busy ? "Saving…" : submit}</button>
      </div>
    </form>
  );
}

export const PERIODS = ["today", "yesterday", "this_week", "last_week", "last_7_days", "this_month", "last_month", "last_30_days", "this_quarter", "this_year", "all_time"];
export const PeriodSelect = ({ value, onChange }: { value: string; onChange: (v: string) => void }) => (
  <select aria-label="Period" className="!w-44" value={value} onChange={(e) => onChange(e.target.value)}>
    {PERIODS.map((p) => <option key={p} value={p}>{label(p)}</option>)}
  </select>
);

export const formatTime = (iso: string) => new Date(iso).toLocaleString();
