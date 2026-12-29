"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { MessageCircle, Send, RotateCcw, PanelRightOpen, X, Phone } from "lucide-react";
import { Card, Check, Turn, getChat, sendMessage, startChat } from "@/lib/api";
import { PropertyCard } from "./PropertyCard";
import { Inspector } from "./Inspector";

type Msg = { role: "user" | "bot"; text: string; cards?: Card[] };

const NODE_LABEL: Record<string, string> = {
  guardrails: "Reading your message…",
  understand: "Understanding…",
  answer_side: "Looking that up…",
  policy: "Checking our listings…",
  respond: "Writing a reply…",
};
const STORAGE_KEY = "ar-thread";

export function ChatWidget() {
  const [open, setOpen] = useState(true);
  const [inspect, setInspect] = useState(false);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [turn, setTurn] = useState<Turn | null>(null);
  const [checks, setChecks] = useState<Check[]>([]);
  const [quick, setQuick] = useState<string[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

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
      setError("Can't reach the assistant. Is the API running on port 8000?");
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

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [msgs, busy]);

  async function send(text: string) {
    const t = text.trim();
    if (!t || !threadId || busy) return;
    setInput("");
    setQuick([]);
    setError(null);
    setMsgs((m) => [...m, { role: "user", text: t }]);
    setBusy("Reading your message…");
    try {
      const res = await sendMessage(threadId, t, (node) => setBusy(NODE_LABEL[node] ?? "Thinking…"));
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

  if (!open) {
    return (
      <button onClick={() => setOpen(true)} className="fixed bottom-6 right-6 z-40 flex items-center gap-2 rounded-full bg-[#1f3a30] px-5 py-3.5 text-sm font-medium text-white shadow-xl shadow-black/20 transition hover:bg-[#2a4d40]">
        <MessageCircle className="h-5 w-5" /> Chat with us
      </button>
    );
  }

  return (
    <div className="fixed inset-0 z-40 flex justify-end md:inset-auto md:bottom-6 md:right-6">
      {inspect && (
        <div className="absolute inset-0 z-10 md:static md:mr-3 md:h-[640px] md:overflow-hidden md:rounded-2xl md:shadow-2xl">
          <Inspector turn={turn} checks={checks} onClose={() => setInspect(false)} />
        </div>
      )}
      <div className="flex h-full w-full flex-col overflow-hidden bg-[#faf8f4] shadow-2xl shadow-black/25 md:h-[640px] md:w-[400px] md:rounded-2xl md:border md:border-stone-200">
        <header className="flex items-center gap-3 bg-[#1f3a30] px-4 py-3 text-white">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#c9a86a] font-serif text-sm font-semibold text-[#1f3a30]">A&R</div>
          <div className="flex-1">
            <p className="text-sm font-semibold">Ashcombe & Rowe</p>
            <p className="flex items-center gap-1 text-[11px] text-emerald-100/80"><span className="h-1.5 w-1.5 rounded-full bg-emerald-400" /> Online · replies in seconds</p>
          </div>
          <button title="Lead inspector" onClick={() => setInspect((v) => !v)} className={`rounded-lg p-1.5 hover:bg-white/10 ${inspect ? "bg-white/15" : ""}`} aria-label="Toggle inspector"><PanelRightOpen className="h-4 w-4" /></button>
          <button title="Start over" onClick={begin} className="rounded-lg p-1.5 hover:bg-white/10" aria-label="Start a new chat"><RotateCcw className="h-4 w-4" /></button>
          <button title="Minimise" onClick={() => setOpen(false)} className="rounded-lg p-1.5 hover:bg-white/10" aria-label="Close chat"><X className="h-4 w-4" /></button>
        </header>

        <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4" aria-live="polite">
          {msgs.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : "flex flex-col items-start gap-2"}>
              <div className={`max-w-[85%] whitespace-pre-line rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${m.role === "user" ? "rounded-br-sm bg-[#1f3a30] text-white" : "rounded-bl-sm border border-stone-200 bg-white text-stone-800 shadow-sm"}`}>
                {m.cards && m.cards.length > 1 ? m.text.split("\n").filter((l) => !/^\d+\. /.test(l)).join("\n") : m.text}
              </div>
              {m.cards && m.cards.length > 0 && (
                <div className="-mx-4 flex w-[calc(100%+2rem)] gap-2.5 overflow-x-auto px-4 pb-1">
                  {m.cards.map((c) => <PropertyCard key={c.property_id} card={c} />)}
                </div>
              )}
            </div>
          ))}
          {busy && (
            <div className="flex items-center gap-2 text-xs text-stone-500">
              <span className="flex gap-1"><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-stone-400" /><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-stone-400 [animation-delay:120ms]" /><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-stone-400 [animation-delay:240ms]" /></span>
              {busy}
            </div>
          )}
          {error && <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</p>}
          <div ref={endRef} />
        </div>

        {quick.length > 0 && !busy && (
          <div className="flex flex-wrap gap-2 px-4 pb-2">
            {quick.map((q) => (
              <button key={q} onClick={() => send(q)} className="rounded-full border border-[#1f3a30]/25 bg-white px-3 py-1.5 text-xs font-medium text-[#1f3a30] transition hover:bg-[#1f3a30] hover:text-white">{q}</button>
            ))}
          </div>
        )}

        <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex items-center gap-2 border-t border-stone-200 bg-white px-3 py-3">
          <input value={input} onChange={(e) => setInput(e.target.value)} maxLength={1000} placeholder={turn?.ended ? "Type to start again…" : "Type your message…"} className="flex-1 rounded-full bg-stone-100 px-4 py-2.5 text-sm text-stone-900 outline-none ring-[#1f3a30]/30 placeholder:text-stone-400 focus:ring-2" aria-label="Message" />
          <button type="submit" disabled={!input.trim() || !!busy} className="flex h-10 w-10 items-center justify-center rounded-full bg-[#1f3a30] text-white transition hover:bg-[#2a4d40] disabled:opacity-40" aria-label="Send"><Send className="h-4 w-4" /></button>
        </form>
        <p className="flex items-center justify-center gap-1 bg-white pb-2 text-[10px] text-stone-400"><Phone className="h-3 w-3" /> Prefer to talk? 020 7946 0100</p>
      </div>
    </div>
  );
}
