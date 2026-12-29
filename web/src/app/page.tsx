import { Elevator } from "@lucasmarkes/hairline/react";
import { ChatWidget } from "@/components/ChatWidget";
import { SiteHeader } from "@/components/SiteHeader";

const SERVICES = [
  {
    title: "Buying a new-build",
    text: "Brand-new homes from £1 million, most with a 10-year build warranty. Several developments can be reserved off-plan.",
  },
  {
    title: "Buying a resale home",
    text: "Period houses, mansion flats and family homes across our six branch areas, at any budget.",
  },
  {
    title: "Selling your home",
    text: "A free valuation with no obligation, no upfront costs, and a fee you pay only when the sale completes.",
  },
];

const BRANCHES = [
  { name: "Chelsea", area: "Chelsea, South Kensington, West Brompton", phone: "020 7946 0210" },
  { name: "Hampstead", area: "Hampstead, St John's Wood, West Hampstead", phone: "020 7946 0320" },
  { name: "Richmond", area: "Richmond, Kew, East Sheen", phone: "020 7946 0430" },
  { name: "Guildford", area: "Guildford and the villages around it", phone: "01632 960110" },
  { name: "Cobham", area: "Cobham, Esher, Weybridge", phone: "01632 960220" },
  { name: "Oxford", area: "Central and North Oxford", phone: "01632 960330" },
];

const FACTS = [
  { figure: "247", label: "homes on our books" },
  { figure: "6", label: "branches" },
  { figure: "£0", label: "fees for buyers" },
];

export default function Home() {
  return (
    <>
      <SiteHeader />
      <main>
        <section className="mx-auto grid max-w-[1200px] gap-10 px-6 pb-16 pt-10 lg:grid-cols-[minmax(0,1fr)_420px] lg:gap-16 lg:pt-14">
          <div className="flex min-w-0 flex-col">
            <h1 className="max-w-[12ch] font-display text-[44px] leading-[1.04] tracking-[-0.02em] [overflow-wrap:break-word] md:text-[64px] md:tracking-[-0.03em]">
              Prime homes in London, Surrey and Oxford
            </h1>
            <p className="mt-5 max-w-[34rem] text-lg leading-7 text-ink-2">
              Tell us what you are looking for, or what you want to sell, and a negotiator will call you back within 24 hours.
            </p>
            <dl className="mt-8 grid max-w-[30rem] grid-cols-3 border-t border-line">
              {FACTS.map((f) => (
                <div key={f.label} className="border-r border-line pr-4 pt-4 last:border-r-0 [&:not(:first-child)]:pl-4">
                  <dt className="sr-only">{f.label}</dt>
                  <dd className="font-mono text-2xl leading-none tabular-nums">{f.figure}</dd>
                  <dd className="mt-2 text-[13px] leading-5 text-ink-3">{f.label}</dd>
                </div>
              ))}
            </dl>
            <div className="figures mt-auto hidden w-full max-w-[360px] pt-8 lg:block">
              <Elevator intensity={0.6} play aria-label="Line drawing of a four floor building with a lift that follows the pointer" />
            </div>
          </div>
          <div id="chat" className="min-w-0 scroll-mt-20">
            <ChatWidget />
          </div>
        </section>

        <section id="services" className="border-t border-line">
          <div className="mx-auto max-w-[1200px] px-6 py-16">
            <h2 className="font-display text-[32px] leading-tight">How we can help</h2>
            <div className="mt-8 divide-y divide-line border-y border-line">
              {SERVICES.map((s) => (
                <div key={s.title} className="grid gap-2 py-6 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] md:gap-10">
                  <h3 className="text-base font-medium">{s.title}</h3>
                  <p className="max-w-[40rem] text-ink-2">{s.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="branches" className="border-t border-line bg-card">
          <div className="mx-auto max-w-[1200px] px-6 py-16">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <h2 className="font-display text-[32px] leading-tight">Our branches</h2>
              <p className="text-sm text-ink-3">Head office, 22 Halden Mews, Mayfair, London W1K 2PX, 020 7946 0100</p>
            </div>
            <ul className="mt-8 grid gap-x-10 sm:grid-cols-2 lg:grid-cols-3">
              {BRANCHES.map((b) => (
                <li key={b.name} className="border-t border-line py-4">
                  <p className="font-medium">{b.name}</p>
                  <p className="text-sm text-ink-2">{b.area}</p>
                  <p className="mt-1 text-[13px] tabular-nums text-ink-3">{b.phone}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <footer className="mx-auto max-w-[1200px] px-6 py-8 text-[13px] text-ink-3">
          Ashcombe &amp; Rowe Estates is a fictional agency made for a technical assignment.
        </footer>
      </main>
    </>
  );
}
