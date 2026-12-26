import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, BarChart, Load, PageHeader, PeriodSelect, Stat, Table, formatTime, label } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";

export function DashboardPage() {
  const [period, setPeriod] = useState("last_7_days");
  const state = useApi(() => api.dashboard(period), [period]);
  return (
    <>
      <PageHeader title="Overview"><PeriodSelect value={period} onChange={setPeriod} /></PageHeader>
      <Load state={state}>{(d) => {
        const money = (v: string) => `${d.settings.currency} ${v}`;
        return (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Stat title="Products" value={d.inventory.total_products} />
              <Stat title="Units in stock" value={d.inventory.total_units} />
              <Stat title="Needs restocking" value={d.inventory.low_stock_count} hint="At or below reorder level" />
              <Stat title="Out of stock" value={d.inventory.out_of_stock_count} />
              <Stat title="Today's revenue" value={money(d.today.revenue)} hint={`${d.today.transaction_count} sale(s), excl. tax`} />
              <Stat title="Period revenue" value={money(d.period.revenue)} hint={`${d.period.transaction_count} sale(s), ${d.period.units_sold} units`} />
              {d.period.gross_profit !== undefined && <Stat title="Period gross profit" value={money(d.period.gross_profit)} hint="Revenue − cost of goods sold" />}
              {d.inventory.stock_value_at_cost !== undefined && <Stat title="Inventory value" value={money(d.inventory.stock_value_at_cost)} hint="At cost price" />}
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <section className="card">
                <h2 className="mb-2 font-semibold">Daily revenue</h2>
                <BarChart data={(d.period.daily ?? []).slice(-31).map((x) => ({ label: x.date, value: Number(x.revenue), text: x.revenue }))} empty="No sales in this period." />
              </section>
              <section className="card">
                <h2 className="mb-2 font-semibold">Top-selling products</h2>
                <BarChart data={d.top_products.map((p) => ({ label: p.name, value: p.units }))} empty="No sales in this period." />
              </section>
              <section className="card">
                <h2 className="mb-2 font-semibold">Stock by category (units)</h2>
                <BarChart data={d.inventory.categories.map((c) => ({ label: c.category, value: c.units }))} />
              </section>
              {d.purchasing && (
                <section className="card">
                  <h2 className="mb-2 font-semibold">Suppliers and purchase orders</h2>
                  <p className="mb-2 text-sm text-slate-600">{d.purchasing.supplier_count} supplier(s)</p>
                  <ul className="space-y-1 text-sm">
                    {Object.entries(d.purchasing.orders_by_status).map(([status, n]) => <li key={status} className="flex justify-between"><span>{label(status)}</span><b>{n}</b></li>)}
                  </ul>
                  <Link className="link mt-2 inline-block text-sm" to="/purchase-orders">View orders</Link>
                </section>
              )}
            </div>
            <h2 className="font-semibold">Needs restocking</h2>
            <Table rows={d.restock} rowKey={(r) => r.id} empty="Everything is above its reorder level." columns={[
              { header: "Product", cell: (r) => r.name }, { header: "Stock", cell: (r) => r.stock, right: true },
              { header: "Reorder level", cell: (r) => r.reorder_level, right: true }, { header: "Status", cell: (r) => <Badge value={r.stock_status} /> }]} />
            <h2 className="font-semibold">Recent sales</h2>
            <Table rows={d.recent_sales} rowKey={(r) => r.sale_id} empty="No sales in this period." columns={[
              { header: "#", cell: (r) => r.sale_id }, { header: "Time", cell: (r) => r.local_time }, { header: "Items", cell: (r) => r.items },
              { header: "Total", cell: (r) => money(r.total), right: true }, { header: "Status", cell: (r) => <Badge value={r.status} /> }]} />
            <h2 className="font-semibold">Recent stock movements</h2>
            <Table rows={d.recent_movements} rowKey={(r) => r.id} columns={[
              { header: "Time", cell: (r) => formatTime(r.at) }, { header: "Product", cell: (r) => r.product },
              { header: "Type", cell: (r) => label(r.type) }, { header: "Change", cell: (r) => r.quantity_change, right: true }]} />
          </div>
        );
      }}</Load>
    </>
  );
}
