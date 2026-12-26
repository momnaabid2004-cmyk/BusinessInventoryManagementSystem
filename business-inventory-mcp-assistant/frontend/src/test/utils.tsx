import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { AuthContext } from "../app/auth";

const ALL = ["products:read", "products:write", "inventory:read", "inventory:write", "sales:read", "sales:create",
  "returns:write", "reports:read", "suppliers:read", "suppliers:write", "purchases:read", "purchases:write",
  "users:manage", "settings:manage"];

export function renderApp(node: ReactNode, permissions = ALL, path = "/") {
  return render(
    <AuthContext.Provider value={{
      ready: true, can: (p) => permissions.includes(p), signIn: async () => {}, signOut: async () => {},
      session: { access_token: "t", permissions, user: { id: 1, username: "tester", role: "admin", full_name: "" } },
    }}>
      <MemoryRouter initialEntries={[path]}>{node}</MemoryRouter>
    </AuthContext.Provider>,
  );
}
