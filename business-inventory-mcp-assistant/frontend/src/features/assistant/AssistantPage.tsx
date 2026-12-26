import { useEffect, useRef, useState, type FormEvent } from "react";
import { useAuth } from "../../app/auth";
import { ErrorBox, PageHeader } from "../../components/ui";
import { api } from "../../services/api";
import type { Block, Confirmation } from "../../types";
import { BlockView } from "./BlockView";
import { ConfirmationCard } from "./ConfirmationCard";

interface Message { role: "user" | "assistant"; text: string; blocks?: Block[]; confirmations?: Confirmation[] }

const EXAMPLES = ["Show products that need restocking", "Which products are out of stock?", "What were our sales last week?",
  "Top five products by units sold this month", "How many units of SKU-100 are available?", "Sell 2 of SKU-100"];

export function AssistantPage() {
  const { session } = useAuth();
  const storageKey = `conversation:${session?.user.id}`;
  const [conversationId, setConversationId] = useState(() => {
    const id = sessionStorage.getItem(storageKey) ?? crypto.randomUUID();
    sessionStorage.setItem(storageKey, id);
    return id;
  });
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [activity, setActivity] = useState("");
  const [error, setError] = useState("");
  const [failed, setFailed] = useState("");
  const [available, setAvailable] = useState(true);
  const busy = activity !== "";
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => { api.chatStatus().then((s) => setAvailable(s.available)).catch(() => {}); }, []);
  useEffect(() => {
    let current = true;
    api.chatHistory(conversationId).then((h) => current && setMessages((m) => (m.length ? m : h.messages))).catch(() => {});
    return () => { current = false; };
  }, [conversationId]);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth" }); }, [messages, activity]);

  const ask = async (question: string, isRetry = false) => {
    if (!question.trim() || busy) return;
    setText(""); setError(""); setFailed(""); setActivity("Thinking…");
    if (!isRetry) setMessages((m) => [...m, { role: "user", text: question }]);
    try {
      await api.chat(question, conversationId, (event) => {
        if (event.type === "activity") setActivity(event.label);
        else if (event.type === "final") setMessages((m) => [...m, { role: "assistant", text: event.reply, blocks: event.blocks, confirmations: event.confirmations }]);
        else { setError(event.error.message); setFailed(question); }
      });
    } catch (e) {
      setError((e as Error).message);
      setFailed(question);
    }
    setActivity("");
  };

  const restart = () => {
    const id = crypto.randomUUID();
    sessionStorage.setItem(storageKey, id);
    setMessages([]); setError(""); setFailed(""); setConversationId(id);
  };

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-3">
      <PageHeader title="Assistant"><button className="btn-ghost" disabled={busy} onClick={restart}>New conversation</button></PageHeader>
      {!available && <ErrorBox message="AI chat is not configured: add OPENAI_API_KEY or GEMINI_API_KEY to backend/.env and restart. All other pages work without it." />}
      {messages.length === 0 && (
        <div className="card">
          <p className="mb-2 text-sm text-slate-600">Ask about stock, sales or suppliers. Try:</p>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((q) => <button key={q} className="btn-ghost" disabled={busy || !available} onClick={() => ask(q)}>{q}</button>)}
          </div>
        </div>
      )}
      <div className="space-y-3" aria-live="polite">
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "flex justify-end" : "space-y-2"}>
            <p data-role={m.role} className={`max-w-[90%] rounded-2xl px-4 py-2 text-sm whitespace-pre-wrap ${m.role === "user" ? "bg-teal-700 text-white" : "border border-slate-200 bg-white"}`}>{m.text}</p>
            {m.blocks?.map((b, n) => <BlockView key={n} block={b} />)}
            {m.confirmations?.map((c) => <ConfirmationCard key={c.confirmation_id} action={c} conversationId={conversationId} />)}
          </div>
        ))}
        {busy && <p role="status" className="animate-pulse text-sm text-slate-500">{activity}</p>}
        {error && <ErrorBox message={error} onRetry={failed ? () => ask(failed, true) : undefined} />}
        <div ref={end} />
      </div>
      <form className="sticky bottom-0 flex gap-2 bg-slate-50 py-2" onSubmit={(e: FormEvent) => { e.preventDefault(); ask(text); }}>
        <input aria-label="Message" maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask a question…" />
        <button className="btn" disabled={busy || !available || !text.trim()}>Send</button>
      </form>
    </div>
  );
}
