import { useState } from "react";
import { BarChart, Load, PageHeader, PeriodSelect, Stat, Table, label } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";

export function ReportsPage() {
  const [period, setPeriod] = useState("this_month");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [category, setCategory] = useState("");
  const range = start && end ? { start_date: start, end_date: end, category } : { period, category };
  const categories = useApi(api.categories, []);
  const state = useApi(async () => ({ summary: await api.salesReport(range), top: await api.topProducts({ ...range, limit: 10 }) }), [period, start, end, category]);
  return (
    <>
      <PageHeader title="Sales reports">
        <PeriodSelect value={period} onChange={(p) => { setPeriod(p); setStart(""); setEnd(""); }} />
        <input aria-label="From date" className="!w-40" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
        <input aria-label="To date" className="!w-40" type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
        <select aria-label="Category" className="!w-40" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>{categories.data?.map((c) => <option key={c.id}>{c.name}</option>)}
        </select>
      </PageHeader>
      <Load state={state}>{({ summary: s, top }) => (
        <div className="space-y-4">
          <p className="text-sm text-slate-600">{s.range.start_date} to {s.range.end_date} · {s.currency}</p>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {(["revenue", "transaction_count", "units_sold", "average_order_value", "gross_sales", "discounts", "refunds_excluding_tax", "tax_collected", "cost_of_goods_sold", "gross_profit"] as const)
              .filter((k) => s[k] !== undefined).map((k) => <Stat key={k} title={label(k)} value={s[k]} />)}
          </div>
          <p className="text-xs text-slate-500">{s.basis}</p>
          {s.daily && <section className="card"><h2 className="mb-2 font-semibold">Revenue by day</h2>
            <BarChart data={s.daily.map((d) => ({ label: d.date, value: Number(d.revenue), text: d.revenue }))} empty="No sales in this period." /></section>}
          <h2 className="font-semibold">Top products</h2>
          <Table rows={top.items} rowKey={(r) => r.sku} empty="No sales in this period." columns={[
            { header: "Rank", cell: (r) => r.rank }, { header: "Product", cell: (r) => r.name }, { header: "Category", cell: (r) => r.category },
            { header: "Units", cell: (r) => r.units, right: true }, { header: "Revenue", cell: (r) => r.revenue, right: true }]} />
        </div>
      )}</Load>
    </>
  );
}
