"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowUp, PanelRight, RotateCcw } from "lucide-react";
import { Card, Check, Turn, getChat, sendMessage, startChat } from "@/lib/api";
import { PropertyCard } from "./PropertyCard";
import { Inspector } from "./Inspector";

type Msg = { role: "user" | "bot"; text: string; cards?: Card[] };

const NODE_LABEL: Record<string, string> = {
  guardrails: "Reading your message",
  understand: "Working out what you need",
  answer_side: "Looking that up",
  policy: "Checking our listings",
  respond: "Writing a reply",
};
const STORAGE_KEY = "ar-thread";

export function ChatWidget() {
  const [inspect, setInspect] = useState(false);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [turn, setTurn] = useState<Turn | null>(null);
  const [checks, setChecks] = useState<Check[]>([]);
  const [quick, setQuick] = useState<string[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const listRef = useRef<HTMLDivElement>(null);

  const begin = useCallback(async () => {
    setError(null);
    try {
      const t = await startChat();
      localStorage.setItem(STORAGE_KEY, t.thread_id);
      setThreadId(t.thread_id);
      setMsgs([{ role: "bot", text: t.reply }]);
      setTurn(t);
      setChecks([]);
      setQuick(t.quick_replies);
    } catch {
      setError("The assistant is not answering right now. Please call us on 020 7946 0100.");
    }
  }, []);

  useEffect(() => {
    (async () => {
      const saved = localStorage.getItem(STORAGE_KEY);
      const restored = saved ? await getChat(saved).catch(() => null) : null;
      if (saved && restored) {
        setThreadId(saved);
        setMsgs(restored.history);
        setTurn({ thread_id: saved, reply: "", step: restored.step, ended: restored.ended, quick_replies: [], cards: [], checks: [], slots: restored.slots, analysis: null, side_sources: [], metrics: {} });
      } else {
        await begin();
      }
    })();
  }, [begin]);

  // scroll only the message list, never the page around it
  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [msgs, busy]);

  async function send(text: string) {
    const t = text.trim();
    if (!t || !threadId || busy) return;
    setInput("");
    setQuick([]);
    setError(null);
    setMsgs((m) => [...m, { role: "user", text: t }]);
    setBusy("Reading your message");
    try {
      const res = await sendMessage(threadId, t, (node) => setBusy(NODE_LABEL[node] ?? "Thinking"));
      setMsgs((m) => [...m, { role: "bot", text: res.reply, cards: res.cards }]);
      setTurn(res);
      setChecks((c) => {
        // a rule re-run with the same result is not news; keep the inspector timeline readable
        const seen = new Set(c.map((x) => `${x.rule}|${x.detail}|${x.passed}`));
        return [...c, ...res.checks.filter((x) => !seen.has(`${x.rule}|${x.detail}|${x.passed}`))];
      });
      setQuick(res.quick_replies);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      {inspect && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <button className="absolute inset-0 bg-ink/20" aria-label="Close inspector" onClick={() => setInspect(false)} />
          <div className="relative h-full w-full sm:w-[400px]">
            <Inspector turn={turn} checks={checks} onClose={() => setInspect(false)} />
          </div>
        </div>
      )}
      <div className="flex h-[min(680px,82vh)] min-h-[520px] flex-col overflow-hidden rounded-2xl border border-line-2 bg-card">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-line pl-4 pr-2">
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium leading-5">Talk to Ashcombe &amp; Rowe</p>
            <p className="truncate text-[13px] leading-5 text-ink-3">Ask about buying or selling</p>
          </div>
          <button title="Lead inspector" onClick={() => setInspect(true)} className="flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-[13px] text-ink-2 transition-colors hover:bg-raised hover:text-ink" aria-label="Open lead inspector">
            <PanelRight className="h-4 w-4" strokeWidth={1.5} /> <span className="hidden sm:inline">Inspector</span>
          </button>
          <button title="Start over" onClick={begin} className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-2 transition-colors hover:bg-raised hover:text-ink" aria-label="Start a new chat">
            <RotateCcw className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </header>

        <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto px-4 py-4" aria-live="polite">
          {msgs.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : "flex flex-col items-start gap-2"}>
              <div className={`max-w-[88%] whitespace-pre-line rounded-xl px-3.5 py-2.5 text-[14px] leading-[21px] ${m.role === "user" ? "bg-accent text-on-accent" : "bg-raised text-ink"}`}>
                {m.cards && m.cards.length > 1 ? m.text.split("\n").filter((l) => !/^\d+\. /.test(l)).join("\n") : m.text}
              </div>
              {m.cards && m.cards.length > 0 && (
                <div className="-mx-4 flex w-[calc(100%+2rem)] gap-2 overflow-x-auto px-4 pb-1">
                  {m.cards.map((c) => <PropertyCard key={c.property_id} card={c} />)}
                </div>
              )}
            </div>
          ))}
          {msgs.length === 0 && !error && <p className="text-[13px] text-ink-3">Connecting to the assistant</p>}
          {busy && <p className="text-[13px] text-ink-3">{busy}</p>}
          {error && <p className="rounded-lg border border-negative/20 bg-negative/5 px-3 py-2 text-[13px] text-negative">{error}</p>}
        </div>

        {quick.length > 0 && !busy && (
          <div className="flex flex-wrap gap-2 px-4 pb-3">
            {quick.map((q) => (
              <button key={q} onClick={() => send(q)} className="h-8 rounded-lg border border-line-2 bg-card px-3 text-[13px] text-ink transition-colors hover:bg-raised">{q}</button>
            ))}
          </div>
        )}

        <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex items-center gap-2 border-t border-line p-3">
          <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000} placeholder={turn?.ended ? "Type to start again" : "Message"} className="h-10 min-w-0 flex-1 rounded-[10px] border border-line bg-page px-3 text-[14px] text-ink outline-none placeholder:text-ink-3 focus-visible:border-line-2" aria-label="Message" />
          <button type="submit" disabled={!input.trim() || !!busy} className="flex h-10 items-center gap-1.5 rounded-[10px] bg-accent px-3.5 text-[14px] text-on-accent transition-colors hover:bg-accent-2 active:scale-[0.98] disabled:opacity-40" aria-label="Send">
            Send <ArrowUp className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </form>
        <p className="border-t border-line px-4 py-2.5 text-[13px] text-ink-3">Rather talk to someone? Call <a href="tel:02079460100" className="tabular-nums text-ink-2 underline decoration-line-2 underline-offset-2 hover:text-ink">020 7946 0100</a></p>
      </div>
    </>
  );
}
