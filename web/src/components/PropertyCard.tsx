import { BedDouble, Bath } from "lucide-react";
import { Card, gbp } from "@/lib/api";

const STATUS: Record<Card["status"], { label: string; tone: string }> = {
  available: { label: "Available", tone: "text-positive" },
  under_offer: { label: "Under offer", tone: "text-caution" },
  sold: { label: "Sold", tone: "text-ink-3" },
};

export function PropertyCard({ card }: { card: Card }) {
  const status = STATUS[card.status];
  return (
    <div className="flex w-60 shrink-0 flex-col rounded-xl border border-line-2 bg-card p-3">
      <div className="flex items-center justify-between gap-2 text-[12px] leading-4">
        <span className="truncate text-ink-3">{card.category === "new_build" ? "New-build" : "Resale"}, {card.type.toLowerCase()}</span>
        <span className={`shrink-0 ${status.tone}`}>{status.label}</span>
      </div>
      <p className="mt-2 line-clamp-2 text-[14px] font-medium leading-5">{card.name}</p>
      <p className="mt-0.5 text-[13px] leading-5 text-ink-2">{card.town}, <span className="font-mono text-[12px]">{card.postcode}</span></p>
      <div className="mt-auto flex items-end justify-between border-t border-line pt-2.5 [margin-top:max(12px,auto)]">
        <span className="font-mono text-[15px] leading-none tabular-nums">{gbp(card.price_gbp)}</span>
        <span className="flex items-center gap-2.5 text-[13px] leading-none text-ink-2">
          <span className="flex items-center gap-1" title="Bedrooms"><BedDouble className="h-4 w-4 text-ink-3" strokeWidth={1.5} />{card.bedrooms}</span>
          <span className="flex items-center gap-1" title="Bathrooms"><Bath className="h-4 w-4 text-ink-3" strokeWidth={1.5} />{card.bathrooms}</span>
        </span>
      </div>
    </div>
  );
}
