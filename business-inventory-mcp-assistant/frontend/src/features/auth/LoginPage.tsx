import { useAuth } from "../../app/auth";
import { Form } from "../../components/ui";

export function LoginPage() {
  const { signIn } = useAuth();
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center p-4">
      <div className="card">
        <h1 className="mb-1 text-xl font-semibold">Shop Assistant</h1>
        <p className="mb-4 text-sm text-slate-500">Sign in to manage inventory and sales.</p>
        <Form submit="Sign in"
          fields={[{ name: "username", label: "Username", required: true }, { name: "password", label: "Password", type: "password", required: true }]}
          onSubmit={(v) => signIn(String(v.username), String(v.password))} />
      </div>
    </main>
  );
}
