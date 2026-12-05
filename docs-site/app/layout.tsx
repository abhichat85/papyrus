import type { Metadata } from "next";
import localFont from "next/font/local";
import { RootProvider } from "fumadocs-ui/provider/next";
import { DocsAnalytics } from "@/lib/docs-analytics";
import { source } from "@/lib/source";
import { SITE_URL } from "@/lib/site";
import "./global.css";

// The web site's two faces, self-hosted (app/fonts, OFL-1.1): Archivo for
// every word a person reads, JetBrains Mono for code.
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
  metadataBase: new URL(SITE_URL),
  title: { default: "Papyrus docs", template: "%s · Papyrus docs" },
  description:
    "Documentation for Papyrus: convert PDF, Word, PowerPoint, Excel, HTML and more into clean Markdown with the CLI, Python library, MCP server or HTTP API. No LLM in the conversion path.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="light" className={`${sans.variable} ${mono.variable}`}>
      <body>
        {/* Light only (DESIGN.md): next-themes is off, so no dark class and no toggle. */}
        <RootProvider theme={{ enabled: false }}>{children}</RootProvider>
        <DocsAnalytics pages={source.getPages().map((page) => page.url)} />
      </body>
    </html>
  );
}
