import { useState } from "react";
import { useAuth } from "../../app/auth";
import { Form, Load, Modal, PageHeader, Pager, Table, formatTime, label } from "../../components/ui";
import { useApi } from "../../hooks/useApi";
import { api } from "../../services/api";
import type { User } from "../../types";

const ROLES = ["admin", "manager", "staff"];

function Users() {
  const state = useApi(api.users, []);
  const [editing, setEditing] = useState<User | "new" | null>(null);
  return (
    <section className="space-y-2">
      <div className="flex justify-between"><h2 className="font-semibold">Users</h2><button className="btn" onClick={() => setEditing("new")}>Add user</button></div>
      <Load state={state}>{(users) => (
        <Table rows={users} rowKey={(u) => u.id} columns={[
          { header: "Username", cell: (u) => u.username }, { header: "Name", cell: (u) => u.full_name },
          { header: "Role", cell: (u) => label(u.role) }, { header: "Active", cell: (u) => (u.is_active ? "Yes" : "No") },
          { header: "", cell: (u) => <button className="link" onClick={() => setEditing(u)}>Edit</button> }]} />
      )}</Load>
      {editing && (
        <Modal title={editing === "new" ? "Add user" : `Edit ${editing.username}`} onClose={() => setEditing(null)}>
          <Form submit="Save user" fields={[
            ...(editing === "new" ? [{ name: "username", label: "Username", required: true }] : []),
            { name: "full_name", label: "Full name", initial: editing === "new" ? "" : editing.full_name },
            { name: "role", label: "Role", type: "select", options: ROLES, required: true, initial: editing === "new" ? "staff" : editing.role },
            { name: "password", label: editing === "new" ? "Password (10+ characters)" : "New password (optional)", type: "password", required: editing === "new" },
            ...(editing === "new" ? [] : [{ name: "is_active", label: "Active", type: "checkbox" as const, initial: editing.is_active }]),
          ]}
            onSubmit={async (v) => {
              if (editing === "new") await api.createUser(v);
              else await api.updateUser(editing.id, { ...v, password: v.password || null });
              setEditing(null); state.reload();
            }} />
        </Modal>
      )}
    </section>
  );
}

function AuditLog() {
  const [page, setPage] = useState(1);
  const state = useApi(() => api.auditLogs({ page }), [page]);
  return (
    <section className="space-y-2">
      <h2 className="font-semibold">Audit log</h2>
      <Load state={state}>{(data) => (
        <>
          <Table rows={data.items} rowKey={(a) => a.id} columns={[
            { header: "Time", cell: (a) => formatTime(a.at) }, { header: "User", cell: (a) => a.user },
            { header: "Action", cell: (a) => label(a.action) }, { header: "Record", cell: (a) => `${a.entity_type} ${a.entity_id ?? ""}` }]} />
          <Pager page={page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      )}</Load>
    </section>
  );
}

export function SettingsPage() {
  const { can, signOut } = useAuth();
  const settings = useApi(api.settings, []);
  const [notice, setNotice] = useState("");
  return (
    <div className="space-y-6">
      <PageHeader title="Settings"><button className="btn-ghost" onClick={signOut}>Sign out</button></PageHeader>
      {notice && <p role="status" className="text-sm text-emerald-700">{notice}</p>}
      <section className="card">
        <h2 className="mb-2 font-semibold">Change my password</h2>
        <Form submit="Change password" fields={[
          { name: "current", label: "Current password", type: "password", required: true },
          { name: "next", label: "New password (10+ characters)", type: "password", required: true }]}
          onSubmit={async (v) => { await api.changePassword(String(v.current), String(v.next)); setNotice("Password changed."); }} />
      </section>
      {can("settings:manage") && (
        <section className="card">
          <h2 className="mb-2 font-semibold">Business</h2>
          <Load state={settings}>{(s) => (
            <Form submit="Save settings" fields={[
              { name: "business_name", label: "Business name", initial: s.business_name, required: true },
              { name: "currency", label: "Currency (ISO code)", initial: s.currency, required: true },
              { name: "timezone", label: "Timezone (IANA)", initial: s.timezone, required: true },
              { name: "tax_rate_percent", label: "Sales tax %", type: "number", step: "0.01", min: 0, initial: s.tax_rate_percent, required: true },
              { name: "allow_backorder", label: "Allow selling beyond stock (backorder)", type: "checkbox", initial: s.allow_backorder }]}
              onSubmit={async (v) => { await api.saveSettings(v); setNotice("Settings saved."); }} />
          )}</Load>
        </section>
      )}
      {can("users:manage") && <><Users /><AuditLog /></>}
    </div>
  );
}
