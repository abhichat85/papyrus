import Link from "next/link";
import type { NavSection } from "@/lib/nav";
import { Icon } from "./icons";

/** A tab's sections: an icon and mono label per section, then its pages. */
export function NavSections({
  sections,
  pathname,
  onNavigate,
}: {
  sections: NavSection[];
  pathname: string;
  onNavigate?: () => void;
}) {
  return (
    <>
      {sections.map((section) => {
        const labelId = `nav-${section.name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
        return (
          <section key={section.name} className="nav-section" aria-labelledby={labelId}>
            <h2 className="nav-section-label" id={labelId}>
              <Icon name={section.icon} />
              {section.name}
            </h2>
            <ul className="nav-list">
              {section.items.map((item) => {
                const current = item.isPage && item.url === pathname;
                return (
                  <li key={item.url}>
                    {item.external ? (
                      <a className="nav-link" href={item.url} target="_blank" rel="noreferrer">
                        <span className="nav-dot" aria-hidden="true" />
                        {item.title}
                        <Icon name="arrow-up-right" className="ico nav-ext" />
                        <span className="sr-only"> (opens in a new tab)</span>
                      </a>
                    ) : item.isPage ? (
                      <Link
                        className="nav-link"
                        href={item.url}
                        aria-current={current ? "page" : undefined}
                        onClick={onNavigate}
                      >
                        <span className="nav-dot" aria-hidden="true" />
                        {item.title}
                      </Link>
                    ) : (
                      <a className="nav-link" href={item.url}>
                        <span className="nav-dot" aria-hidden="true" />
                        {item.title}
                      </a>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
    </>
  );
}
