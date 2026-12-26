export interface Line { sku: string; quantity: string; extra: string }
export const emptyLine = (): Line => ({ sku: "", quantity: "1", extra: "" });

/** Editable product lines for sales and purchase orders. */
export function LineItems({ lines, onChange, extraLabel, options }: {
  lines: Line[]; onChange: (lines: Line[]) => void; extraLabel: string;
  options: { value: string; label: string }[];
}) {
  const set = (i: number, patch: Partial<Line>) => onChange(lines.map((l, n) => (n === i ? { ...l, ...patch } : l)));
  return (
    <div className="space-y-2">
      {lines.map((line, i) => (
        <div key={i} className="grid grid-cols-[1fr_5rem_7rem_auto] gap-2">
          <select aria-label={`Product ${i + 1}`} value={line.sku} required onChange={(e) => set(i, { sku: e.target.value })}>
            <option value="">Select product…</option>
            {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
          <input aria-label={`Quantity ${i + 1}`} type="number" min={1} step={1} required value={line.quantity} onChange={(e) => set(i, { quantity: e.target.value })} />
          <input aria-label={`${extraLabel} ${i + 1}`} type="number" min={0} step="0.01" placeholder={extraLabel} value={line.extra} onChange={(e) => set(i, { extra: e.target.value })} />
          <button type="button" className="btn-ghost" aria-label={`Remove line ${i + 1}`} disabled={lines.length === 1} onClick={() => onChange(lines.filter((_, n) => n !== i))}>✕</button>
        </div>
      ))}
      <button type="button" className="btn-ghost" onClick={() => onChange([...lines, emptyLine()])}>+ Add line</button>
    </div>
  );
}
