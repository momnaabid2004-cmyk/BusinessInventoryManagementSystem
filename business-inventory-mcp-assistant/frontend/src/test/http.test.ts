import { api } from "../services/api";
import { request } from "../services/http";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

test("refreshes an expired session once and repeats the request", async () => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce(json({ error: { message: "expired" } }, 401))
    .mockResolvedValueOnce(json({ access_token: "new" }))
    .mockResolvedValueOnce(json({ ok: 1 }));
  vi.stubGlobal("fetch", fetchMock);
  expect(await request("/products")).toEqual({ ok: 1 });
  expect(fetchMock.mock.calls[2][1].headers.Authorization).toBe("Bearer new");
});

test("surfaces the server's error message", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ error: { message: "Insufficient stock", code: "x" } }, 409)));
  await expect(request("/sales")).rejects.toThrow("Insufficient stock");
});

test("parses streamed chat events split across chunks", async () => {
  const chunks = ['data: {"type":"activity","label":"A"}\n\ndata: {"type":"fi', 'nal","reply":"ok","blocks":[],"confirmations":[]}\n\n'];
  const body = new ReadableStream({ start(c) { chunks.forEach((x) => c.enqueue(new TextEncoder().encode(x))); c.close(); } });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body)));
  const events: string[] = [];
  await api.chat("hi", "conversation", (e) => events.push(e.type));
  expect(events).toEqual(["activity", "final"]);
});
