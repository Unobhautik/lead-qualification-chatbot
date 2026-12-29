import { Building2, KeyRound, ShieldCheck } from "lucide-react";
import { ChatWidget } from "@/components/ChatWidget";
import { SiteHeader } from "@/components/SiteHeader";

const BRANCHES = [
  { name: "Chelsea", area: "Chelsea, South Kensington, West Brompton" },
  { name: "Hampstead", area: "Hampstead, St John's Wood, West Hampstead" },
  { name: "Richmond", area: "Richmond, Kew, East Sheen" },
  { name: "Guildford", area: "Guildford and surrounding villages" },
  { name: "Cobham", area: "Cobham, Esher, Weybridge" },
  { name: "Oxford", area: "Central and North Oxford" },
];

export default function Home() {
  return (
    <>
      <SiteHeader />
      <main>
        <section className="relative overflow-hidden">
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_left,#dfe8df_0%,transparent_55%),radial-gradient(ellipse_at_bottom_right,#efe3cc_0%,transparent_50%)]" />
          <div className="relative mx-auto grid max-w-6xl gap-10 px-6 pb-20 pt-16 md:grid-cols-2 md:pt-24">
            <div>
              <p className="mb-4 text-xs font-semibold uppercase tracking-[0.2em] text-[#8a6d3b]">Independent estate agents since 2004</p>
              <h1 className="font-serif text-4xl leading-tight text-[#1f3a30] md:text-6xl">Prime homes in London, Surrey and Oxford.</h1>
              <p className="mt-5 max-w-md text-stone-600">New-build and resale homes from £1 million, and a selling service built around you. Tell our assistant what you are looking for and a negotiator will call you back within 24 hours.</p>
              <div className="mt-8 flex flex-wrap gap-3 text-sm">
                <span className="rounded-full bg-white px-4 py-2 shadow-sm">247 homes listed</span>
                <span className="rounded-full bg-white px-4 py-2 shadow-sm">6 branches</span>
                <span className="rounded-full bg-white px-4 py-2 shadow-sm">No buyer fees</span>
              </div>
            </div>
          </div>
        </section>

        <section className="mx-auto grid max-w-6xl gap-6 px-6 py-14 md:grid-cols-3">
          {[
            { icon: Building2, id: "buy", title: "Buying a new-build", text: "Brand-new homes from £1 million with 10-year build warranties, many available off-plan." },
            { icon: KeyRound, id: "sell", title: "Selling your home", text: "Free valuations, no upfront costs, and a dedicated negotiator from listing to completion." },
            { icon: ShieldCheck, id: "resale", title: "Resale homes", text: "Period houses, mansion flats and family homes across our six branch areas." },
          ].map(({ icon: Icon, id, title, text }) => (
            <div key={id} id={id} className="rounded-2xl border border-stone-200 bg-white p-6">
              <Icon className="h-6 w-6 text-[#8a6d3b]" />
              <h2 className="mt-4 font-serif text-xl text-[#1f3a30]">{title}</h2>
              <p className="mt-2 text-sm text-stone-600">{text}</p>
            </div>
          ))}
        </section>

        <section id="branches" className="border-t border-stone-200 bg-white">
          <div className="mx-auto max-w-6xl px-6 py-14">
            <h2 className="font-serif text-2xl text-[#1f3a30]">Our branches</h2>
            <div className="mt-6 grid gap-4 sm:grid-cols-2 md:grid-cols-3">
              {BRANCHES.map((b) => (
                <div key={b.name} className="rounded-xl bg-[#faf8f4] p-4">
                  <p className="font-medium">{b.name}</p>
                  <p className="text-sm text-stone-500">{b.area}</p>
                </div>
              ))}
            </div>
            <p className="mt-8 text-sm text-stone-500">Head office: 22 Halden Mews, Mayfair, London W1K 2PX · 020 7946 0100</p>
          </div>
        </section>
        <footer className="py-8 text-center text-xs text-stone-400">Ashcombe & Rowe Estates is a fictional agency used for a technical assignment.</footer>
      </main>
      <ChatWidget />
    </>
  );
}
