import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

// The three faces stand for the three sides of the product: the human
// document, the engine, and the machine output.
//
// Self-hosted (app/fonts, OFL-1.1, from Fontsource) rather than
// next/font/google: that fetches from Google at build time, and a bad
// response there fails the build — in CI, or on a launch-day deploy.
// Each file is the latin variable-weight face, covering the same weights
// the Google import requested.
const display = localFont({
  src: "./fonts/bricolage-grotesque-latin-wght-normal.woff2",
  weight: "200 800",
  variable: "--font-display",
  display: "swap",
});

const body = localFont({
  src: "./fonts/newsreader-latin-wght-normal.woff2",
  weight: "200 800",
  variable: "--font-body",
  display: "swap",
});

const mono = localFont({
  src: "./fonts/jetbrains-mono-latin-wght-normal.woff2",
  weight: "100 800",
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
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
    <html lang="en" className={`${display.variable} ${body.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
