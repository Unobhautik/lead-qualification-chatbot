"use client";

import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { SiteHeader } from "@/components/SiteHeader";
import { Lead, gbp, getLeads } from "@/lib/api";

const JOURNEY: Record<string, string> = { A: "New-build buyer", B: "Resale buyer", C: "Specific property", D: "Seller" };

export default function LeadsPage() {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    setLeads(await getLeads().catch(() => []));
    setLoading(false);
  }
  useEffect(() => {
    const first = setTimeout(load, 0);
    const t = setInterval(load, 10000);
    return () => {
      clearTimeout(first);
      clearInterval(t);
    };
  }, []);

  return (
    <>
      <SiteHeader />
      <main className="mx-auto max-w-[1200px] px-6 py-12">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-display text-[36px] leading-tight">Qualified leads</h1>
            <p className="mt-2 max-w-[36rem] text-ink-2">Visitors who passed their journey&apos;s checks and left their details. Each one is due a call back within 24 hours.</p>
          </div>
          <button onClick={load} className="flex h-9 items-center gap-2 rounded-lg border border-line-2 bg-card px-3 text-sm transition-colors hover:bg-raised">
            <RefreshCw className="h-4 w-4 text-ink-2" strokeWidth={1.5} /> {loading ? "Refreshing" : "Refresh"}
          </button>
        </div>
        <div className="mt-8 overflow-x-auto rounded-xl border border-line-2 bg-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-line text-[13px] text-ink-3">
              <tr>
                {["When", "Name", "Journey", "Budget", "Postcode", "Homes shown", "Phone", "Email"].map((h) => <th key={h} className="whitespace-nowrap px-4 py-3 font-normal">{h}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {leads.length === 0 && (
                <tr><td colSpan={8} className="px-4 py-12 text-center text-ink-3">{loading ? "Loading leads" : "No qualified leads yet. Try the chat on the home page."}</td></tr>
              )}
              {leads.map((l) => (
                <tr key={l.id} className="transition-colors hover:bg-page">
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-[13px] tabular-nums text-ink-2">{new Date(l.created_at).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" })}</td>
                  <td className="px-4 py-3 font-medium">{l.name ?? "–"}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-ink-2">{JOURNEY[l.journey] ?? l.journey}</td>
                  <td className="px-4 py-3 font-mono text-[13px] tabular-nums">{l.budget ? gbp(l.budget) : "–"}</td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-[13px]">{l.postcode ?? "–"}</td>
                  <td className="px-4 py-3 font-mono text-[13px] text-ink-2">{l.match_ids.join(", ") || "–"}</td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-[13px]">{l.phone}</td>
                  <td className="px-4 py-3 text-[13px] text-ink-2">{l.email}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </>
  );
}
