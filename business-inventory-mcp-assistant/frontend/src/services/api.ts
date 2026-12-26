/** Typed API layer. Components never call fetch directly. */
import type * as T from "../types";
import { query, request, send, type Session } from "./http";

type Params = Record<string, string | number | undefined | null>;
const post = <R>(path: string, body: unknown = {}, headers?: Record<string, string>) =>
  request<R>(path, { method: "POST", body, headers });
const patch = <R>(path: string, body: unknown) => request<R>(path, { method: "PATCH", body });
/** A fresh key per form submission, so a network retry cannot record the same write twice. */
export const idempotency = (key: string) => ({ "Idempotency-Key": key });

export const api = {
  login: (username: string, password: string) => post<Session>("/auth/login", { username, password }),
  logout: () => post<void>("/auth/logout"),
  changePassword: (current_password: string, new_password: string) =>
    post<void>("/auth/change-password", { current_password, new_password }),

  dashboard: (period: string) => request<T.Dashboard>(`/dashboard${query({ period })}`),
  products: (p: Params) => request<T.Page<T.Product>>(`/products${query(p)}`),
  product: (id: number) => request<T.Product>(`/products/${id}`),
  createProduct: (body: object) => post<T.Product>("/products", body),
  updateProduct: (id: number, body: object) => patch<T.Product>(`/products/${id}`, body),
  categories: () => request<T.Category[]>("/categories"),

  inventory: (p: Params) => request<T.Page<T.Product>>(`/inventory${query(p)}`),
  inventorySummary: () => request<T.InventorySummary>("/inventory/summary"),
  movements: (p: Params) => request<T.Page<T.Movement>>(`/inventory/movements${query(p)}`),
  adjust: (body: object, key: string) => post("/inventory/adjustments", body, idempotency(key)),
  reverseMovement: (id: number, reason: string, key: string) =>
    post(`/inventory/movements/${id}/reverse`, { reason }, idempotency(key)),

  sales: (p: Params) => request<T.Page<T.SaleRow>>(`/sales${query(p)}`),
  sale: (id: number) => request<T.Sale>(`/sales/${id}`),
  createSale: (body: object, key: string) => post<T.Sale>("/sales", body, idempotency(key)),
  cancelSale: (id: number, reason: string, key: string) =>
    post(`/sales/${id}/cancel`, { reason }, idempotency(key)),
  createReturn: (body: object, key: string) => post("/returns", body, idempotency(key)),
  salesReport: (p: Params) => request<T.SalesSummary>(`/reports/sales${query(p)}`),
  topProducts: (p: Params) => request<{ items: T.TopProduct[] }>(`/reports/top-products${query(p)}`),

  suppliers: (p: Params) => request<T.Page<T.Supplier>>(`/suppliers${query(p)}`),
  supplier: (id: number) => request<T.SupplierDetail>(`/suppliers/${id}`),
  createSupplier: (body: object) => post<T.Supplier>("/suppliers", body),
  updateSupplier: (id: number, body: object) => patch<T.Supplier>(`/suppliers/${id}`, body),
  linkProduct: (id: number, body: object) => post(`/suppliers/${id}/products`, body),

  orders: (p: Params) => request<T.Page<T.PurchaseOrder>>(`/purchase-orders${query(p)}`),
  createOrder: (body: object) => post<T.PurchaseOrder>("/purchase-orders", body),
  orderAction: (id: number, action: "submit" | "cancel") => post(`/purchase-orders/${id}/${action}`),
  receiveOrder: (id: number, items: object[], key: string) =>
    post(`/purchase-orders/${id}/receive`, { items }, idempotency(key)),

  settings: () => request<T.Settings>("/settings"),
  saveSettings: (body: object) => request<T.Settings>("/settings", { method: "PUT", body }),
  users: () => request<T.User[]>("/users"),
  createUser: (body: object) => post<T.User>("/users", body),
  updateUser: (id: number, body: object) => patch<T.User>(`/users/${id}`, body),
  auditLogs: (p: Params) =>
    request<T.Page<{ id: number; user: string; action: string; entity_type: string; entity_id: number | null; at: string }>>(
      `/audit-logs${query(p)}`),

  chatStatus: () => request<{ available: boolean }>("/chat/status"),
  chatHistory: (id: string) => request<{ messages: { role: "user" | "assistant"; text: string }[] }>(`/chat/${id}`),
  confirm: (id: string, conversation_id: string) =>
    post<T.Confirmation>(`/confirmations/${id}/confirm`, { conversation_id }),
  cancelConfirmation: (id: string, conversation_id: string) =>
    post<T.Confirmation>(`/confirmations/${id}/cancel`, { conversation_id }),

  /** Sends one chat message and reports server-sent events as they arrive. */
  async chat(message: string, conversation_id: string, onEvent: (e: T.ChatEvent) => void) {
    const response = await send("/chat/stream", { method: "POST", body: { message, conversation_id } });
    const reader = response.body!.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finished = false;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop()!;
      for (const part of parts) {
        if (!part.startsWith("data: ")) continue;
        const event = JSON.parse(part.slice(6)) as T.ChatEvent;
        finished ||= event.type !== "activity";
        onEvent(event);
      }
    }
    if (!finished) throw new Error("The connection closed before the reply arrived. Please try again.");
  },
};
