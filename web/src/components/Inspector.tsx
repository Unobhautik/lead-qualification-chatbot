"use client";

import { CheckCircle2, XCircle, Gauge, Braces, BookOpen, ListChecks, Route, X } from "lucide-react";
import { Check, Turn, gbp } from "@/lib/api";

// flowchart lanes and the step ids the back end reports
const LANES: { id: string; label: string; steps: { id: string; label: string }[]; color: string }[] = [
  { id: "S", label: "Start", color: "bg-stone-500", steps: [
    { id: "HOME", label: "Home" }, { id: "ASK_NAME", label: "Name" }, { id: "BUY_SELL", label: "Buy / sell" },
    { id: "SPECIFIC", label: "Specific?" }, { id: "NB_RESALE", label: "New / resale" }] },
  { id: "A", label: "A · New-build", color: "bg-sky-600", steps: [{ id: "A1", label: "A1 Budget" }, { id: "A3", label: "A3 Postcode" }] },
  { id: "B", label: "B · Resale", color: "bg-teal-600", steps: [{ id: "B1", label: "B1 Budget" }, { id: "B2", label: "B2 Postcode" }] },
  { id: "C", label: "C · Specific", color: "bg-violet-600", steps: [
    { id: "C1", label: "C1 Which" }, { id: "C1_PICK", label: "Pick one" }, { id: "C5", label: "C5 Budget" }] },
  { id: "D", label: "D · Seller", color: "bg-amber-600", steps: [{ id: "D1", label: "D1 Postcode" }] },
  { id: "E", label: "E · Contact", color: "bg-emerald-700", steps: [
    { id: "E1", label: "E1 Phone" }, { id: "E2", label: "E2 Email" }, { id: "E3", label: "E3 Close" },
    { id: "REASSIST", label: "Reassist" }] },
];

const SLOT_LABELS: [string, string][] = [
  ["name", "Name"], ["intent", "Intent"], ["category", "Category"], ["budget", "Budget"], ["postcode", "Postcode"],
  ["property_query", "Property asked"], ["selected_property", "Property id"], ["journey", "Qualified via"],
  ["outcome", "Outcome"], ["phone", "Phone"], ["email", "Email"],
];

function fmt(key: string, v: unknown): string {
  if (v === null || v === undefined || v === "") return "–";
  if (key === "budget" && typeof v === "number") return gbp(v);
  return String(v);
}

export function Inspector({ turn, checks, onClose }: { turn: Turn | null; checks: Check[]; onClose: () => void }) {
  const step = turn?.step ?? "HOME";
  const slots = turn?.slots ?? {};
  const analysis = turn?.analysis
    ? Object.fromEntries(Object.entries(turn.analysis).filter(([, v]) => v !== null && v !== false && v !== ""))
    : null;
  return (
    <aside className="flex h-full w-full flex-col overflow-hidden bg-[#111a16] text-stone-200 md:w-[380px]">
      <div className="flex items-center justify-between border-b border-white/10 px-4 py-3">
        <div>
          <p className="text-sm font-semibold text-white">Lead inspector</p>
          <p className="text-[11px] text-stone-400">What the agent sees and decides, live</p>
        </div>
        <button onClick={onClose} className="rounded p-1 text-stone-400 hover:bg-white/10 hover:text-white" aria-label="Close inspector">
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="flex-1 space-y-5 overflow-y-auto px-4 py-4 text-xs">
        <section>
          <h3 className="mb-2 flex items-center gap-1.5 font-semibold uppercase tracking-wider text-stone-400"><Route className="h-3.5 w-3.5" /> Flowchart position</h3>
          <div className="space-y-1.5">
            {LANES.map((lane) => (
              <div key={lane.id} className="flex items-start gap-2">
                <span className={`mt-0.5 w-24 shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold text-white ${lane.color} ${lane.steps.some((s) => s.id === step) || slots.lane === lane.id ? "" : "opacity-40"}`}>{lane.label}</span>
                <div className="flex flex-wrap gap-1">
                  {lane.steps.map((s) => (
                    <span key={s.id} className={`rounded px-1.5 py-0.5 text-[10px] ${s.id === step ? "bg-white font-semibold text-stone-900" : "bg-white/5 text-stone-400"}`}>{s.label}</span>
                  ))}
                </div>
              </div>
            ))}
            {turn?.ended && <p className="pt-1 text-[11px] text-rose-300">Conversation ended ({String(slots.outcome ?? "closed")})</p>}
          </div>
        </section>

        <section>
          <h3 className="mb-2 flex items-center gap-1.5 font-semibold uppercase tracking-wider text-stone-400"><Braces className="h-3.5 w-3.5" /> Captured slots</h3>
          <dl className="grid grid-cols-2 gap-x-3 gap-y-1">
            {SLOT_LABELS.map(([k, label]) => (
              <div key={k} className="contents">
                <dt className="text-stone-500">{label}</dt>
                <dd className="truncate font-mono text-stone-100">{fmt(k, slots[k])}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section>
          <h3 className="mb-2 flex items-center gap-1.5 font-semibold uppercase tracking-wider text-stone-400"><ListChecks className="h-3.5 w-3.5" /> Rule checks (deterministic)</h3>
          {checks.length === 0 ? <p className="text-stone-500">No checks yet.</p> : (
            <ol className="space-y-1">
              {checks.map((c, i) => (
                <li key={i} className="flex gap-1.5">
                  {c.passed ? <CheckCircle2 className="mt-px h-3.5 w-3.5 shrink-0 text-emerald-400" /> : <XCircle className="mt-px h-3.5 w-3.5 shrink-0 text-rose-400" />}
                  <span><span className="text-stone-100">{c.rule}</span> <span className="text-stone-500">{c.detail}</span></span>
                </li>
              ))}
            </ol>
          )}
        </section>

        <section>
          <h3 className="mb-2 flex items-center gap-1.5 font-semibold uppercase tracking-wider text-stone-400"><Braces className="h-3.5 w-3.5" /> Last message, as understood</h3>
          <pre className="whitespace-pre-wrap break-words rounded bg-black/40 p-2 font-mono text-[11px] text-emerald-200">{analysis ? JSON.stringify(analysis, null, 1) : "–"}</pre>
        </section>

        {turn?.side_sources && turn.side_sources.length > 0 && (
          <section>
            <h3 className="mb-2 flex items-center gap-1.5 font-semibold uppercase tracking-wider text-stone-400"><BookOpen className="h-3.5 w-3.5" /> Side answer sources</h3>
            <pre className="whitespace-pre-wrap break-words rounded bg-black/40 p-2 font-mono text-[11px] text-sky-200">{JSON.stringify(turn.side_sources, null, 1)}</pre>
          </section>
        )}

        <section>
          <h3 className="mb-2 flex items-center gap-1.5 font-semibold uppercase tracking-wider text-stone-400"><Gauge className="h-3.5 w-3.5" /> This turn</h3>
          <dl className="grid grid-cols-2 gap-x-3 gap-y-1">
            <dt className="text-stone-500">Understanding</dt><dd className="font-mono">{turn?.metrics?.nlu ?? "–"}</dd>
            <dt className="text-stone-500">Latency</dt><dd className="font-mono">{turn?.metrics?.latency_ms != null ? `${turn.metrics.latency_ms} ms` : "–"}</dd>
            <dt className="text-stone-500">Tokens</dt><dd className="font-mono">{turn?.metrics?.tokens ? `${turn.metrics.tokens.input} in / ${turn.metrics.tokens.output} out` : "–"}</dd>
          </dl>
        </section>
      </div>
    </aside>
  );
}
