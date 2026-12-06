"use client";

import { usePathname } from "next/navigation";
import { activeTab, type NavTab } from "@/lib/nav";
import { NavSections } from "./nav-sections";

/** The left rail: the active tab's sections. Hidden below 1024px (the menu takes over). */
export function Sidebar({ nav }: { nav: NavTab[] }) {
  const pathname = usePathname() ?? "/";
  const tab = activeTab(nav, pathname);
  return (
    <nav className="sidebar" aria-label={tab.name}>
      <div className="sidebar-inner">
        <NavSections sections={tab.sections} pathname={pathname} />
      </div>
    </nav>
  );
}
