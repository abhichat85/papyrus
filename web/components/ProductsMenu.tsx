"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { DOCS_URL } from "@/lib/site";

const COLUMNS = [
  {
    name: "Papyrus Core",
    href: "/core",
    line: "The open-source engine. Runs on your machine.",
    links: [
      ["Install", "/core#install"],
      ["MCP server", "/core#surfaces"],
      ["Self-host", "/core#hosting"],
    ],
  },
  {
    name: "Papyrus Cloud",
    href: "/cloud",
    line: "Papyrus in your browser. Nothing to install.",
    links: [
      ["Convert a file", "/#convert"],
      ["Convert a link", "/cloud#link"],
      ["Free tools", "/tools"],
    ],
  },
  {
    name: "Papyrus Dev",
    href: "/dev",
    line: "The same engine as a hosted API.",
    links: [
      ["First call", "/dev#call"],
      ["Limits", "/dev#limits"],
      ["Request access", "/dev#access"],
    ],
  },
] as const;

const SURFACES = [
  ["CLI", "/core#surfaces"],
  ["Python", "/core#surfaces"],
  ["MCP", "/core#surfaces"],
  ["Docker", "/core#surfaces"],
  ["HTTP API", "/dev"],
  ["Docs", DOCS_URL],
] as const;

/** The Products menu: a native disclosure, so it works by keyboard and without JavaScript. */
export default function ProductsMenu() {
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
        Products
        <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true">
          <path d="M1.5 3.5 5 7l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
      </summary>
      <div className="menu-panel">
        {COLUMNS.map((column) => (
          <div className="menu-col" key={column.name}>
            <Link className="menu-head" href={column.href} onClick={() => ref.current?.removeAttribute("open")}>
              {column.name}
            </Link>
            <p className="menu-line">{column.line}</p>
            <ul>
              {column.links.map(([label, href]) => (
                <li key={label}>
                  <Link href={href} onClick={() => ref.current?.removeAttribute("open")}>
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
        <div className="menu-col menu-col--surfaces">
          <p className="menu-head menu-head--plain">Surfaces</p>
          <ul className="menu-surfaces">
            {SURFACES.map(([label, href]) => (
              <li key={label}>
                <Link href={href} onClick={() => ref.current?.removeAttribute("open")}>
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
