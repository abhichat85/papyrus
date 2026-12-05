"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { activeTab, type NavTab, type SearchEntry } from "@/lib/nav";
import { Icon } from "./icons";
import { NavSections } from "./nav-sections";
import { SearchDialog } from "./search-dialog";

/**
 * The one bar on every page: wordmark and DOCS tag, the two tabs, search,
 * the web site and GitHub. Below 1024px a menu button opens the nav as a
 * modal sheet from the left (tabs, sections, the same links).
 */
export function TopBar({
  nav,
  entries,
  webUrl,
  githubUrl,
}: {
  nav: NavTab[];
  entries: SearchEntry[];
  webUrl: string;
  githubUrl: string;
}) {
  const pathname = usePathname() ?? "/";
  const current = activeTab(nav, pathname);

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <MobileMenu nav={nav} pathname={pathname} current={current} webUrl={webUrl} githubUrl={githubUrl} />
        <Link href="/" className="wordmark" aria-label="Papyrus docs, home">
          Papyrus<span className="wordmark-tag">Docs</span>
        </Link>
        <nav className="tabs" aria-label="Docs sections">
          {nav.map((tab) => (
            <Link key={tab.name} href={tab.url} className="tab" aria-current={tab === current ? "true" : undefined}>
              {tab.name}
            </Link>
          ))}
        </nav>
        <div className="topbar-end">
          <SearchDialog entries={entries} />
          <a className="topbar-link topbar-website" href={webUrl}>
            Website
            <Icon name="arrow-up-right" />
          </a>
          <a className="topbar-icon" href={githubUrl} aria-label="Papyrus on GitHub">
            <Icon name="github" />
          </a>
        </div>
      </div>
    </header>
  );
}

function MobileMenu({
  nav,
  pathname,
  current,
  webUrl,
  githubUrl,
}: {
  nav: NavTab[];
  pathname: string;
  current: NavTab;
  webUrl: string;
  githubUrl: string;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [tabName, setTabName] = useState(current.name);
  const shown = nav.find((tab) => tab.name === tabName) ?? current;

  const settle = () => delete document.documentElement.dataset.locked;
  const close = () => {
    dialogRef.current?.close();
    settle();
  };

  // Each page opens the menu on its own tab; navigating closes it.
  useEffect(() => {
    setTabName(current.name);
    if (dialogRef.current?.open) close();
  }, [pathname, current.name]); // eslint-disable-line react-hooks/exhaustive-deps

  const open = () => {
    dialogRef.current?.showModal();
    document.documentElement.dataset.locked = "";
  };

  return (
    <>
      <button type="button" className="menu-button" onClick={open} aria-label="Open the docs menu" aria-haspopup="dialog">
        <Icon name="menu" />
      </button>
      <dialog
        ref={dialogRef}
        className="menu-sheet"
        aria-label="Docs menu"
        onCancel={settle}
        onClose={settle}
        onClick={(event) => {
          if (event.target === dialogRef.current) close();
        }}
      >
        <div className="menu-panel">
          <div className="menu-head">
            <span className="wordmark" aria-hidden="true">
              Papyrus<span className="wordmark-tag">Docs</span>
            </span>
            <button type="button" className="topbar-icon" onClick={close} aria-label="Close the menu">
              <Icon name="x" />
            </button>
          </div>
          {nav.length > 1 && (
            <div className="menu-tabs" role="group" aria-label="Docs sections">
              {nav.map((tab) => (
                <button
                  key={tab.name}
                  type="button"
                  className="menu-tab"
                  aria-pressed={tab.name === shown.name}
                  onClick={() => setTabName(tab.name)}
                >
                  {tab.name}
                </button>
              ))}
            </div>
          )}
          <nav className="menu-nav" aria-label={shown.name}>
            <NavSections sections={shown.sections} pathname={pathname} onNavigate={close} />
          </nav>
          <div className="menu-foot">
            <a className="topbar-link" href={webUrl}>
              Website
              <Icon name="arrow-up-right" />
            </a>
            <a className="topbar-link" href={githubUrl}>
              <Icon name="github" />
              GitHub
            </a>
          </div>
        </div>
      </dialog>
    </>
  );
}
