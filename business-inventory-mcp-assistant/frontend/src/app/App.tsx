import { useState } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import { AssistantPage } from "../features/assistant/AssistantPage";
import { LoginPage } from "../features/auth/LoginPage";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { InventoryPage } from "../features/inventory/InventoryPage";
import { MovementsPage } from "../features/inventory/MovementsPage";
import { ProductsPage } from "../features/products/ProductsPage";
import { PurchaseOrdersPage } from "../features/purchasing/PurchaseOrdersPage";
import { ReportsPage } from "../features/sales/ReportsPage";
import { SalesPage } from "../features/sales/SalesPage";
import { SettingsPage } from "../features/admin/SettingsPage";
import { SuppliersPage } from "../features/suppliers/SuppliersPage";
import { useAuth } from "./auth";

const PAGES = [
  { path: "/", title: "Overview", element: <DashboardPage />, permission: "inventory:read" },
  { path: "/assistant", title: "Assistant", element: <AssistantPage />, permission: "products:read" },
  { path: "/products", title: "Products", element: <ProductsPage />, permission: "products:read" },
  { path: "/inventory", title: "Inventory", element: <InventoryPage />, permission: "inventory:read" },
  { path: "/movements", title: "Stock movements", element: <MovementsPage />, permission: "inventory:read" },
  { path: "/sales", title: "Sales", element: <SalesPage />, permission: "sales:read" },
  { path: "/reports", title: "Reports", element: <ReportsPage />, permission: "reports:read" },
  { path: "/suppliers", title: "Suppliers", element: <SuppliersPage />, permission: "suppliers:read" },
  { path: "/purchase-orders", title: "Purchase orders", element: <PurchaseOrdersPage />, permission: "purchases:read" },
  { path: "/settings", title: "Settings", element: <SettingsPage />, permission: "products:read" },
];

export function Shell() {
  const { session, can, signOut } = useAuth();
  const [menu, setMenu] = useState(false);
  const pages = PAGES.filter((p) => can(p.permission)); // the server enforces permissions; this only hides links
  return (
    <div className="min-h-screen md:flex">
      <aside className="border-b border-slate-200 bg-white p-3 md:sticky md:top-0 md:h-screen md:w-56 md:shrink-0 md:border-r md:border-b-0">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-teal-800">Shop Assistant</span>
          <button className="btn-ghost md:hidden" aria-expanded={menu} onClick={() => setMenu(!menu)}>Menu</button>
        </div>
        <nav className={`${menu ? "block" : "hidden"} mt-3 space-y-1 md:block`}>
          {pages.map((p) => (
            <NavLink key={p.path} to={p.path} end onClick={() => setMenu(false)}
              className={({ isActive }) => `block rounded-lg px-3 py-2 text-sm ${isActive ? "bg-teal-50 font-semibold text-teal-800" : "text-slate-600 hover:bg-slate-100"}`}>{p.title}</NavLink>
          ))}
          <div className="border-t border-slate-200 pt-2 text-xs text-slate-500">
            <p className="px-3">{session?.user.username} · {session?.user.role}</p>
            <button className="link px-3 py-2 text-sm" onClick={signOut}>Sign out</button>
          </div>
        </nav>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-6">
        <Routes>
          {pages.map((p) => <Route key={p.path} path={p.path} element={p.element} />)}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

export function App() {
  const { session, ready } = useAuth();
  if (!ready) return <p role="status" className="p-6 text-sm text-slate-500">Loading…</p>;
  if (!session) return <LoginPage />;
  return <BrowserRouter><Shell key={session.user.id} /></BrowserRouter>;
}
