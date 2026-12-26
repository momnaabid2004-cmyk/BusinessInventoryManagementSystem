import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AssistantPage } from "../features/assistant/AssistantPage";
import { api } from "../services/api";
import type { ChatEvent, Confirmation } from "../types";
import { renderApp } from "./utils";

const action: Confirmation = {
  confirmation_id: "abc", action: "record_sale", title: "Record sale", status: "pending", result: null,
  expires_at: "", preview: { total: "21.00", items: [{ name: "Apple Juice", quantity: 2, line_total: "21.00" }] },
};
const final = (extra: Partial<Extract<ChatEvent, { type: "final" }>> = {}): ChatEvent =>
  ({ type: "final", reply: "Here you go", blocks: [], confirmations: [], ...extra });

beforeEach(() => {
  vi.spyOn(api, "chatStatus").mockResolvedValue({ available: true });
  vi.spyOn(api, "chatHistory").mockResolvedValue({ messages: [] });
});

async function ask(text: string) {
  await userEvent.type(screen.getByLabelText("Message"), text);
  await userEvent.click(screen.getByRole("button", { name: "Send" }));
}

test("sends a message and shows the reply with a table", async () => {
  const chat = vi.spyOn(api, "chat").mockImplementation(async (_m, _c, on) => on(final({
    blocks: [{ type: "table", title: "Products", columns: ["name"], rows: [{ name: "Apple Juice" }] }],
  })));
  renderApp(<AssistantPage />);
  await ask("stock?");
  expect(await screen.findByText("Here you go")).toBeInTheDocument();
  expect(screen.getByRole("cell", { name: "Apple Juice" })).toBeInTheDocument();
  expect(chat).toHaveBeenCalledWith("stock?", expect.any(String), expect.any(Function));
});

test("shows tool activity while waiting", async () => {
  let finish!: () => void;
  vi.spyOn(api, "chat").mockImplementation((_m, _c, on) => {
    on({ type: "activity", label: "Checking inventory..." });
    return new Promise<void>((resolve) => { finish = () => { on(final()); resolve(); }; });
  });
  renderApp(<AssistantPage />);
  await ask("hello");
  expect(screen.getByRole("status")).toHaveTextContent("Checking inventory...");
  finish();
  expect(await screen.findByText("Here you go")).toBeInTheDocument();
});

test("shows an error and retries", async () => {
  const chat = vi.spyOn(api, "chat")
    .mockRejectedValueOnce(new Error("The AI provider took too long."))
    .mockImplementationOnce(async (_m, _c, on) => on(final()));
  renderApp(<AssistantPage />);
  await ask("hello");
  expect(await screen.findByRole("alert")).toHaveTextContent("took too long");
  await userEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByText("Here you go")).toBeInTheDocument();
  expect(chat).toHaveBeenCalledTimes(2);
});

test("a write happens only after Confirm", async () => {
  vi.spyOn(api, "chat").mockImplementation(async (_m, _c, on) => on(final({ confirmations: [action] })));
  const confirm = vi.spyOn(api, "confirm").mockResolvedValue({ ...action, status: "executed", result: { sale_id: 7 } });
  renderApp(<AssistantPage />);
  await ask("sell 2");
  expect(await screen.findByText(/Apple Juice × 2/)).toBeInTheDocument();
  expect(confirm).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Confirm" }));
  expect(await screen.findByText(/sale #7/)).toBeInTheDocument();
  expect(confirm).toHaveBeenCalledTimes(1);
});

test("Cancel never confirms", async () => {
  vi.spyOn(api, "chat").mockImplementation(async (_m, _c, on) => on(final({ confirmations: [action] })));
  const confirm = vi.spyOn(api, "confirm");
  vi.spyOn(api, "cancelConfirmation").mockResolvedValue({ ...action, status: "cancelled" });
  renderApp(<AssistantPage />);
  await ask("sell 2");
  await userEvent.click(await screen.findByRole("button", { name: "Cancel" }));
  expect(await screen.findByText(/Nothing was changed/)).toBeInTheDocument();
  expect(confirm).not.toHaveBeenCalled();
});

test("explains a missing AI key", async () => {
  vi.spyOn(api, "chatStatus").mockResolvedValue({ available: false });
  renderApp(<AssistantPage />);
  expect(await screen.findByRole("alert")).toHaveTextContent("not configured");
});
