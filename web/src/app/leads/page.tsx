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
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="flex items-end justify-between">
          <div>
            <h1 className="font-serif text-3xl text-[#1f3a30]">Qualified leads</h1>
            <p className="mt-1 text-sm text-stone-500">Visitors who passed their journey&apos;s checks and left contact details. Call back within 24 hours.</p>
          </div>
          <button onClick={load} className="flex items-center gap-1.5 rounded-full border border-stone-300 bg-white px-3 py-1.5 text-xs font-medium hover:bg-stone-50">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>
        <div className="mt-6 overflow-x-auto rounded-2xl border border-stone-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="bg-stone-50 text-xs uppercase tracking-wide text-stone-500">
              <tr>
                {["When", "Name", "Journey", "Budget", "Postcode", "Homes shown", "Phone", "Email"].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {leads.length === 0 && (
                <tr><td colSpan={8} className="px-4 py-10 text-center text-stone-400">{loading ? "Loading…" : "No qualified leads yet. Try the chat on the home page."}</td></tr>
              )}
              {leads.map((l) => (
                <tr key={l.id} className="hover:bg-stone-50/60">
                  <td className="whitespace-nowrap px-4 py-3 text-stone-500">{new Date(l.created_at).toLocaleString("en-GB", { dateStyle: "short", timeStyle: "short" })}</td>
                  <td className="px-4 py-3 font-medium">{l.name ?? "–"}</td>
                  <td className="px-4 py-3"><span className="rounded-full bg-[#1f3a30]/10 px-2 py-0.5 text-xs text-[#1f3a30]">{JOURNEY[l.journey] ?? l.journey}</span></td>
                  <td className="px-4 py-3">{l.budget ? gbp(l.budget) : "–"}</td>
                  <td className="px-4 py-3 font-mono text-xs">{l.postcode ?? "–"}</td>
                  <td className="px-4 py-3 font-mono text-xs">{l.match_ids.join(", ") || "–"}</td>
                  <td className="px-4 py-3 font-mono text-xs">{l.phone}</td>
                  <td className="px-4 py-3 text-xs">{l.email}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </>
  );
}
