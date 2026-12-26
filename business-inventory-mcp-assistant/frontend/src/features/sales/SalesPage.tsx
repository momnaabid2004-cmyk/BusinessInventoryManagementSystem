import { useState } from "react";
import { useAuth } from "../../app/auth";
import { Badge, Load, Modal, PageHeader, Pager, PeriodSelect, Table } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import { NewSale } from "./NewSale";
import { SaleDetail } from "./SaleDetail";

export function SalesPage() {
  const { can } = useAuth();
  const [period, setPeriod] = useState("last_30_days");
  const [product, setProduct] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [openId, setOpenId] = useState<number | null>(null);
  const state = useApi(() => api.sales({ period, product, page }), [period, product, page]);
  return (
    <>
      <PageHeader title="Sales">
        <PeriodSelect value={period} onChange={(p) => { setPeriod(p); setPage(1); }} />
        {can("sales:create") && <button className="btn" onClick={() => setCreating(true)}>New sale</button>}
      </PageHeader>
      <input className="mb-3" aria-label="Filter by product" placeholder="Filter by product name or SKU" value={product} onChange={(e) => { setProduct(e.target.value); setPage(1); }} />
      <Load state={state}>{(data) => (
        <>
          <Table rows={data.items} rowKey={(s) => s.sale_id} empty="No sales in this period." columns={[
            { header: "Sale", cell: (s) => <button className="link" onClick={() => setOpenId(s.sale_id)}>#{s.sale_id}</button> },
            { header: "Time", cell: (s) => s.local_time }, { header: "Items", cell: (s) => s.items },
            { header: "Total", cell: (s) => s.total, right: true }, { header: "Status", cell: (s) => <Badge value={s.status} /> }]} />
          <Pager page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      )}</Load>
      {creating && <Modal title="New sale" onClose={() => setCreating(false)}><NewSale onDone={(sale) => { setCreating(false); state.reload(); setOpenId(sale.sale_id); }} /></Modal>}
      {openId && <Modal title={`Sale #${openId}`} onClose={() => setOpenId(null)}><SaleDetail id={openId} onChanged={state.reload} /></Modal>}
    </>
  );
}
