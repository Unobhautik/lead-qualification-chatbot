export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Card = {
  property_id: string;
  name: string;
  address: string;
  town: string;
  postcode: string;
  category: "new_build" | "resale";
  type: string;
  bedrooms: number;
  bathrooms: number;
  price_gbp: number;
  status: "available" | "under_offer" | "sold";
};

export type Check = { step: string; rule: string; passed: boolean; detail: string };

export type Turn = {
  thread_id: string;
  reply: string;
  step: string;
  ended: boolean;
  quick_replies: string[];
  cards: Card[];
  checks: Check[];
  slots: Record<string, unknown>;
  analysis: Record<string, unknown> | null;
  side_sources: Record<string, unknown>[];
  metrics: { nlu?: string; latency_ms?: number; tokens?: { total: number; input: number; output: number } } & Record<string, unknown>;
};

export type Lead = {
  id: number;
  thread_id: string;
  created_at: string;
  journey: string;
  name: string | null;
  intent: string | null;
  category: string | null;
  budget: number | null;
  postcode: string | null;
  property_id: string | null;
  match_ids: string[];
  phone: string;
  email: string;
};

export async function startChat(): Promise<Turn> {
  const r = await fetch(`${API_URL}/api/chat/start`, { method: "POST" });
  if (!r.ok) throw new Error("Could not start a chat");
  return r.json();
}

export async function getChat(threadId: string) {
  const r = await fetch(`${API_URL}/api/chat/${threadId}`);
  if (!r.ok) return null;
  return r.json() as Promise<{ history: { role: "user" | "bot"; text: string }[]; slots: Record<string, unknown>; step: string; ended: boolean }>;
}

/** Sends one message and reports graph progress as it happens (server-sent events). */
export async function sendMessage(threadId: string, message: string, onNode: (node: string) => void): Promise<Turn> {
  const r = await fetch(`${API_URL}/api/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, message }),
  });
  if (r.status === 429) throw new Error("You're sending messages quickly. Please wait a moment.");
  if (!r.ok || !r.body) throw new Error("Something went wrong. Please try again.");
  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result: Turn | null = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split(/\r?\n\r?\n/);
    buffer = events.pop() ?? "";
    for (const raw of events) {
      const event = /event: (.*)/.exec(raw)?.[1]?.trim();
      const data = raw.split(/\r?\n/).filter((l) => l.startsWith("data:")).map((l) => l.slice(5).trim()).join("");
      if (!data) continue;
      const payload = JSON.parse(data);
      if (event === "node") onNode(payload.node);
      if (event === "result") result = payload.result;
      if (event === "error") throw new Error("The assistant hit a problem. Please call 020 7946 0100.");
    }
  }
  if (!result) throw new Error("No reply received.");
  return result;
}

export async function getLeads(): Promise<Lead[]> {
  const r = await fetch(`${API_URL}/api/leads`, { cache: "no-store" });
  return r.ok ? r.json() : [];
}

export const gbp = (n: number) =>
  new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP", maximumFractionDigits: 0 }).format(n);
