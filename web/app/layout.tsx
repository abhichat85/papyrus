import type { Metadata } from "next";
import localFont from "next/font/local";
import { SITE_URL } from "@/lib/site";
import { SiteAnalytics } from "@/components/SiteAnalytics";
import "./globals.css";

// Two faces. Archivo carries every word a person reads: its width axis
// gives the expanded, heavy lettering of a model-shop presentation board
// for display, and a plain normal width for text. JetBrains Mono is kept
// for what is literally code, data or a measurement.
//
// Self-hosted (app/fonts, OFL-1.1, from Fontsource) rather than
// next/font/google: that fetches from Google at build time, and a bad
// response there fails the build — in CI, or on a launch-day deploy.
const sans = localFont({
  src: "./fonts/archivo-latin-wdth-normal.woff2",
  weight: "100 900",
  variable: "--font-sans",
  display: "swap",
  declarations: [{ prop: "font-stretch", value: "62% 125%" }],
});

const mono = localFont({
  src: "./fonts/jetbrains-mono-latin-wght-normal.woff2",
  weight: "100 800",
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  // Resolves each page's relative canonical (and Open Graph URLs) to an absolute URL.
  metadataBase: new URL(SITE_URL),
  title: "Papyrus — any file in, agent-ready Markdown out",
  description:
    "A universal document ingestion engine. PDF, Word, PowerPoint, Excel, HTML, EPUB and more become clean Markdown with page anchors, provenance and embedding-ready chunks. Runs entirely on your own machine.",
  openGraph: {
    title: "Papyrus — any file in, agent-ready Markdown out",
    description:
      "Universal document ingestion for AI agents. Deterministic, local, no LLM in the conversion path.",
    type: "website",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="light" className={`${sans.variable} ${mono.variable}`}>
      <body>
        {children}
        <SiteAnalytics />
      </body>
    </html>
  );
}
