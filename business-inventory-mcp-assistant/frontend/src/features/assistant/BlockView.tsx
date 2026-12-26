import { Table, label } from "../../components/ui";
import type { Block } from "../../types";

const show = (v: unknown) => (v === null || v === undefined || v === "" ? "—" : String(v).replace(/_/g, " "));

export function BlockView({ block }: { block: Block }) {
  return (
    <section className="space-y-1">
      <h3 className="text-sm font-semibold">{block.title}</h3>
      {block.type === "table" ? (
        <Table rows={block.rows} rowKey={(_, i) => i}
          columns={block.columns.map((c) => ({ header: label(c), cell: (r: Record<string, unknown>) => (c === "type" || c === "status" || c === "stock_status" ? show(r[c]) : String(r[c] ?? "—")) }))} />
      ) : (
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {Object.entries(block.stats).map(([k, v]) => (
            <div key={k} className="rounded-lg border border-slate-200 bg-white p-2">
              <dt className="text-xs text-slate-500">{label(k)}</dt>
              <dd className="font-semibold">{show(v)}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
