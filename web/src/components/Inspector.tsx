"use client";

import { CheckCircle2, XCircle, Gauge, Braces, BookOpen, ListChecks, Route, X } from "lucide-react";
import { Check, Turn, gbp } from "@/lib/api";

// flowchart lanes and the step ids the back end reports
const LANES: { id: string; label: string; steps: { id: string; label: string }[] }[] = [
  { id: "S", label: "Start", steps: [
    { id: "HOME", label: "Home" }, { id: "ASK_NAME", label: "Name" }, { id: "BUY_SELL", label: "Buy / sell" },
    { id: "SPECIFIC", label: "Specific?" }, { id: "NB_RESALE", label: "New / resale" }] },
  { id: "A", label: "A New-build", steps: [{ id: "A1", label: "A1 Budget" }, { id: "A3", label: "A3 Postcode" }] },
  { id: "B", label: "B Resale", steps: [{ id: "B1", label: "B1 Budget" }, { id: "B2", label: "B2 Postcode" }] },
  { id: "C", label: "C Specific", steps: [
    { id: "C1", label: "C1 Which" }, { id: "C1_PICK", label: "Pick one" }, { id: "C5", label: "C5 Budget" }] },
  { id: "D", label: "D Seller", steps: [{ id: "D1", label: "D1 Postcode" }] },
  { id: "E", label: "E Contact", steps: [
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
  const H = "mb-2.5 flex items-center gap-2 text-[13px] text-night-ink-2";
  const I = "h-4 w-4 text-night-ink-3";
  return (
    <aside className="night flex h-full w-full flex-col overflow-hidden border-l border-night-line bg-night-1 text-night-ink">
      <div className="flex h-14 shrink-0 items-center justify-between border-b border-night-line px-4">
        <div>
          <p className="text-sm font-medium leading-5">Lead inspector</p>
          <p className="text-[13px] leading-5 text-night-ink-3">What the agent understood and decided, turn by turn</p>
        </div>
        <button onClick={onClose} className="flex h-8 w-8 items-center justify-center rounded-lg text-night-ink-2 transition-colors hover:bg-night-3 hover:text-night-ink" aria-label="Close inspector">
          <X className="h-4 w-4" strokeWidth={1.5} />
        </button>
      </div>
      <div className="flex-1 space-y-6 overflow-y-auto px-4 py-5 text-[13px] leading-5">
        <section>
          <h3 className={H}><Route className={I} strokeWidth={1.5} /> Where we are in the flowchart</h3>
          <div className="space-y-1.5">
            {LANES.map((lane) => {
              const here = lane.steps.some((s) => s.id === step) || slots.lane === lane.id;
              return (
                <div key={lane.id} className="flex items-start gap-2">
                  <span className={`w-[92px] shrink-0 pt-0.5 text-[12px] ${here ? "text-night-accent" : "text-night-ink-3"}`}>{lane.label}</span>
                  <div className="flex flex-wrap gap-1">
                    {lane.steps.map((s) => (
                      <span key={s.id} className={`rounded-md px-1.5 py-0.5 font-mono text-[11px] ${s.id === step ? "bg-night-ink text-night-0" : "bg-night-2 text-night-ink-3"}`}>{s.label}</span>
                    ))}
                  </div>
                </div>
              );
            })}
            {turn?.ended && <p className="pt-1 text-night-ink-2">Conversation ended: {String(slots.outcome ?? "closed")}</p>}
          </div>
        </section>

        <section>
          <h3 className={H}><Braces className={I} strokeWidth={1.5} /> What we have captured</h3>
          <dl className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-3 gap-y-1 rounded-lg bg-night-2 p-3">
            {SLOT_LABELS.map(([k, label]) => (
              <div key={k} className="contents">
                <dt className="text-night-ink-3">{label}</dt>
                <dd className="truncate font-mono text-[12px] text-night-ink">{fmt(k, slots[k])}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section>
          <h3 className={H}><ListChecks className={I} strokeWidth={1.5} /> Rule checks, run in code</h3>
          {checks.length === 0 ? <p className="text-night-ink-3">No checks yet.</p> : (
            <ol className="space-y-1.5">
              {checks.map((c, i) => (
                <li key={i} className="flex gap-2">
                  {c.passed ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-night-positive" strokeWidth={1.5} /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-night-negative" strokeWidth={1.5} />}
                  <span><span className="font-mono text-[12px] text-night-ink">{c.rule}</span> <span className="text-night-ink-2">{c.detail}</span></span>
                </li>
              ))}
            </ol>
          )}
        </section>

        <section>
          <h3 className={H}><Braces className={I} strokeWidth={1.5} /> Last message, as the model read it</h3>
          <pre className="whitespace-pre-wrap break-words rounded-lg bg-night-0 p-3 font-mono text-[12px] leading-[18px] text-night-ink-2">{analysis ? JSON.stringify(analysis, null, 1) : "None yet"}</pre>
        </section>

        {turn?.side_sources && turn.side_sources.length > 0 && (
          <section>
            <h3 className={H}><BookOpen className={I} strokeWidth={1.5} /> Where the side answer came from</h3>
            <pre className="whitespace-pre-wrap break-words rounded-lg bg-night-0 p-3 font-mono text-[12px] leading-[18px] text-night-ink-2">{JSON.stringify(turn.side_sources, null, 1)}</pre>
          </section>
        )}

        <section>
          <h3 className={H}><Gauge className={I} strokeWidth={1.5} /> This turn</h3>
          <dl className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-3 gap-y-1">
            <dt className="text-night-ink-3">Understanding</dt><dd className="font-mono text-[12px]">{turn?.metrics?.nlu ?? "none"}</dd>
            <dt className="text-night-ink-3">Latency</dt><dd className="font-mono text-[12px] tabular-nums">{turn?.metrics?.latency_ms != null ? `${turn.metrics.latency_ms} ms` : "none"}</dd>
            <dt className="text-night-ink-3">Tokens</dt><dd className="font-mono text-[12px] tabular-nums">{turn?.metrics?.tokens ? `${turn.metrics.tokens.input} in, ${turn.metrics.tokens.output} out` : "none"}</dd>
          </dl>
        </section>
      </div>
    </aside>
  );
}
