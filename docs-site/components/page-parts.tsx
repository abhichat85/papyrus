import Link from "next/link";
import type { MDXComponents } from "mdx/types";
import type { ComponentProps } from "react";
import { locate, neighbours, sectionLabelOf, type NavTab } from "@/lib/nav";
import { GITHUB, WEB_URL } from "@/lib/site";
import { CodeBlock } from "./code-block";
import { Icon, isIconKey } from "./icons";

/** Documentation › Get started › Quickstart. The tab links to its first page; the section is plain text. */
export function Breadcrumbs({ nav, url }: { nav: NavTab[]; url: string }) {
  const where = locate(nav, url);
  if (!where) return null;
  return (
    <nav className="crumbs" aria-label="Breadcrumb">
      <ol>
        <li>
          <Link href={where.tab.url}>{where.tab.name}</Link>
          <Icon name="chevron-right" />
        </li>
        {where.section.name && (
          <li>
            <span>{where.section.name}</span>
            <Icon name="chevron-right" />
          </li>
        )}
        <li>
          <span aria-current="page">{where.item.title}</span>
        </li>
      </ol>
    </nav>
  );
}

/** Previous and next pages in reading order, as two cards at the foot of the sheet. */
export function PrevNext({ nav, url }: { nav: NavTab[]; url: string }) {
  const { previous, next } = neighbours(nav, url);
  if (!previous && !next) return null;
  return (
    <nav className="prev-next" aria-label="Previous and next pages">
      {previous ? (
        <Link className="pn-card pn-card--prev" href={previous.item.url} rel="prev">
          <span className="pn-dir">
            <Icon name="arrow-left" />
            Previous
          </span>
          <span className="pn-title">{previous.item.title}</span>
        </Link>
      ) : (
        <span />
      )}
      {next && (
        <Link className="pn-card pn-card--next" href={next.item.url} rel="next">
          <span className="pn-dir">
            Next
            <Icon name="arrow-right" />
          </span>
          <span className="pn-title">{next.item.title}</span>
        </Link>
      )}
    </nav>
  );
}

/** Links inside a page: site routes go through next/link, the rest stay plain. */
function DocLink({ href = "", ...rest }: ComponentProps<"a">) {
  if (href.startsWith("/") && !href.startsWith("//") && !/\.(json|txt|md)(#|$)/.test(href)) {
    return <Link href={href} {...rest} />;
  }
  return <a href={href} {...rest} />;
}

/** What the Markdown renders through (lib/rehype.ts emits the custom elements). */
export function mdxComponents(nav: NavTab[]): MDXComponents {
  return {
    a: DocLink,
    pre: CodeBlock as MDXComponents["pre"],
    "docs-icon": ({ name }: { name?: string }) => (isIconKey(name) ? <Icon name={name} /> : null),
    "docs-section": ({ href }: { href?: string }) => {
      const label = href ? sectionLabelOf(nav, href) : undefined;
      return label ? <span className="read-next-section">{label}</span> : null;
    },
  } as MDXComponents;
}

/** The fine print under every sheet: where the docs come from, and the files for agents. */
export function DocsFooter() {
  return (
    <footer className="docs-footer">
      <p>
        Papyrus Core is open source under Apache-2.0. These docs are the Markdown in{" "}
        <a href={`${GITHUB}/tree/main/docs`}>docs/ on GitHub</a>.
      </p>
      <ul aria-label="More">
        <li>
          <a href="/llms.txt">llms.txt</a>
        </li>
        <li>
          <a href="/llms-full.txt">llms-full.txt</a>
        </li>
        <li>
          <a href={WEB_URL}>Papyrus website</a>
        </li>
        <li>
          <a href={GITHUB}>GitHub</a>
        </li>
      </ul>
    </footer>
  );
}
