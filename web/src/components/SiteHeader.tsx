import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 border-b border-stone-200/70 bg-[#faf8f4]/85 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
        <Link href="/" className="font-serif text-xl font-semibold tracking-tight text-[#1f3a30]">
          Ashcombe <span className="text-[#c9a86a]">&</span> Rowe
        </Link>
        <nav className="flex items-center gap-6 text-sm text-stone-600">
          <Link href="/#buy" className="hidden hover:text-stone-900 sm:inline">Buy</Link>
          <Link href="/#sell" className="hidden hover:text-stone-900 sm:inline">Sell</Link>
          <Link href="/#branches" className="hidden hover:text-stone-900 sm:inline">Branches</Link>
          <Link href="/leads" className="rounded-full border border-stone-300 px-3 py-1.5 text-xs font-medium hover:bg-white">Sales team view</Link>
        </nav>
      </div>
    </header>
  );
}
