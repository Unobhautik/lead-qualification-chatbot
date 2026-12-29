import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-page/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1200px] items-center justify-between px-6">
        <Link href="/" className="font-display text-[19px] leading-none text-ink">
          Ashcombe &amp; Rowe
        </Link>
        <nav className="flex items-center gap-1 text-sm text-ink-2">
          <Link href="/#services" className="hidden rounded-md px-3 py-2 transition-colors hover:bg-raised hover:text-ink sm:inline">Buy and sell</Link>
          <Link href="/#branches" className="hidden rounded-md px-3 py-2 transition-colors hover:bg-raised hover:text-ink sm:inline">Branches</Link>
          <Link href="/leads" className="ml-2 rounded-lg border border-line-2 bg-card px-3 py-1.5 text-ink transition-colors hover:bg-raised">Sales team view</Link>
        </nav>
      </div>
    </header>
  );
}
