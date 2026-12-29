import type { Metadata } from "next";
import { Gloock, Hanken_Grotesk, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const body = Hanken_Grotesk({ variable: "--font-body", subsets: ["latin"] });
const head = Gloock({ variable: "--font-head", subsets: ["latin"], weight: "400" });
const code = JetBrains_Mono({ variable: "--font-code", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Ashcombe & Rowe Estates",
  description: "Prime homes in London, Surrey and Oxford. Chat with us to buy or sell.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-GB" className={`${body.variable} ${head.variable} ${code.variable} h-full antialiased`}>
      <body className="min-h-full bg-page font-sans text-[15px] leading-[22px] text-ink">{children}</body>
    </html>
  );
}
