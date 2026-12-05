"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { useSignedInHint } from "@/components/NavAccountLink";
import Ico, { type IconName } from "@/components/Ico";
import { CONVERT_HREF, DOCS_URL } from "@/lib/site";

const COLUMNS = [
  {
    name: "Papyrus Core",
    icon: "core",
    href: "/core",
    line: "The open-source engine. Runs on your machine.",
    links: [
      ["Install", "/core#install", "install"],
      ["MCP server", "/core#surfaces", "mcp"],
      ["Self-host", "/core#hosting", "hosting"],
    ],
  },
  {
    name: "Papyrus Cloud",
    icon: "cloud",
    href: "/cloud",
    line: "Papyrus in your browser. Nothing to install.",
    links: [
      ["Convert a file", CONVERT_HREF, "upload"],
      ["Convert a link", "/cloud#link", "link"],
      ["Free tools", "/tools", "tools"],
    ],
  },
  {
    name: "Papyrus Dev",
    icon: "dev",
    href: "/dev",
    line: "The same engine as a hosted API.",
    links: [
      ["First call", "/dev#call", "curl"],
      ["Limits", "/dev#limits", "benchmark"],
      // Papyrus Dev's sign-in: the one route to it on phones, where the nav's "Sign in" is hidden.
      ["Sign in or request access", "/dashboard", "signIn"],
    ],
  },
] as const satisfies readonly {
  name: string;
  icon: IconName;
  href: string;
  line: string;
  links: readonly (readonly [string, string, IconName])[];
}[];

const SURFACES = [
  ["CLI", "/core#surfaces", "cli"],
  ["Python", "/core#surfaces", "python"],
  ["MCP", "/core#surfaces", "mcp"],
  ["Docker", "/core#surfaces", "docker"],
  ["HTTP API", "/dev", "http"],
  ["Docs", DOCS_URL, "docs"],
] as const satisfies readonly (readonly [string, string, IconName])[];

/** The Products menu: a native disclosure, so it works by keyboard and without JavaScript. */
export default function ProductsMenu() {
  const signedIn = useSignedInHint();
  const ref = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    const close = (event: Event) => {
      const menu = ref.current;
      if (!menu?.open) return;
      if (event instanceof KeyboardEvent) {
        if (event.key !== "Escape") return;
        menu.open = false;
        menu.querySelector("summary")?.focus();
        return;
      }
      if (!menu.contains(event.target as Node)) menu.open = false;
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, []);

  return (
    <details className="menu" ref={ref}>
      <summary className="menu-trigger">
        <Ico name="products" />
        Products
        <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
          <path d="M1.5 3.5 5 7l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
      </summary>
      <div className="menu-panel">
        {COLUMNS.map((column) => (
          <div className="menu-col" key={column.name}>
            <Link className="menu-head" href={column.href} onClick={() => ref.current?.removeAttribute("open")}>
              <Ico name={column.icon} />
              {column.name}
            </Link>
            <p className="menu-line">{column.line}</p>
            <ul>
              {column.links.map(([name, href, icon]) => {
                const label = signedIn && href === "/dashboard" ? "Dashboard" : name;
                return (
                <li key={label}>
                  <Link href={href} onClick={() => ref.current?.removeAttribute("open")}>
                    <Ico name={icon} />
                    {label}
                  </Link>
                </li>
                );
              })}
            </ul>
          </div>
        ))}
        <div className="menu-col menu-col--surfaces">
          <p className="menu-head menu-head--plain">Surfaces</p>
          <ul className="menu-surfaces">
            {SURFACES.map(([label, href, icon]) => (
              <li key={label}>
                <Link href={href} onClick={() => ref.current?.removeAttribute("open")}>
                  <Ico name={icon} />
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </details>
  );
}
