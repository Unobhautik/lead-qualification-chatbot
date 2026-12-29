import { BedDouble, Bath, MapPin } from "lucide-react";
import { Card, gbp } from "@/lib/api";

const STATUS = {
  available: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  under_offer: "bg-amber-50 text-amber-700 ring-amber-600/20",
  sold: "bg-stone-100 text-stone-600 ring-stone-500/20",
};

// a calm gradient per property, so cards look distinct without stock photos
const HUES = ["from-[#2f4a3f] to-[#8ca38f]", "from-[#3b3a5a] to-[#a6a3c8]", "from-[#5a3b2e] to-[#c9a58f]", "from-[#2e4a5a] to-[#8fb3c9]"];

export function PropertyCard({ card }: { card: Card }) {
  const hue = HUES[parseInt(card.property_id.replace(/\D/g, ""), 10) % HUES.length];
  return (
    <div className="w-56 shrink-0 overflow-hidden rounded-xl border border-stone-200 bg-white shadow-sm">
      <div className={`relative h-20 bg-gradient-to-br ${hue}`}>
        <span className="absolute left-2 top-2 rounded-full bg-white/90 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-stone-700">
          {card.category === "new_build" ? "New-build" : "Resale"}
        </span>
        <span className={`absolute right-2 top-2 rounded-full px-2 py-0.5 text-[10px] font-medium ring-1 ring-inset ${STATUS[card.status]}`}>
          {card.status.replace("_", " ")}
        </span>
      </div>
      <div className="space-y-1.5 p-3">
        <p className="line-clamp-1 text-sm font-semibold text-stone-900">{card.name}</p>
        <p className="flex items-center gap-1 text-xs text-stone-500">
          <MapPin className="h-3 w-3" /> {card.town}, {card.postcode}
        </p>
        <div className="flex items-center justify-between pt-1">
          <span className="font-serif text-base font-semibold text-[#1f3a30]">{gbp(card.price_gbp)}</span>
          <span className="flex items-center gap-2 text-xs text-stone-600">
            <span className="flex items-center gap-0.5"><BedDouble className="h-3.5 w-3.5" />{card.bedrooms}</span>
            <span className="flex items-center gap-0.5"><Bath className="h-3.5 w-3.5" />{card.bathrooms}</span>
          </span>
        </div>
      </div>
    </div>
  );
}
