"use client";

import { useEffect, useState, type ReactNode } from "react";

export type OutlineItem = { id: string; title: ReactNode };

/**
 * "On this page": the page's H2s, with the one being read marked. The
 * current section is the last heading whose top has passed the bar (plus a
 * margin); at the very bottom of the page it is the last heading.
 */
export function Outline({ items }: { items: OutlineItem[] }) {
  const [active, setActive] = useState(items[0]?.id);

  useEffect(() => {
    if (items.length === 0) return;
    let frame = 0;
    const update = () => {
      frame = 0;
      const offset = 120;
      let current = items[0].id;
      for (const item of items) {
        const heading = document.getElementById(item.id);
        if (heading && heading.getBoundingClientRect().top <= offset) current = item.id;
      }
      const atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      if (atBottom) current = items[items.length - 1].id;
      setActive(current);
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [items]);

  if (items.length === 0) return <aside className="outline" aria-hidden="true" />;

  return (
    <aside className="outline">
      <nav className="outline-inner" aria-labelledby="outline-label">
        <h2 className="outline-label" id="outline-label">
          On this page
        </h2>
        <ul className="outline-list">
          {items.map((item) => (
            <li key={item.id}>
              <a
                href={`#${item.id}`}
                className="outline-link"
                aria-current={item.id === active ? "location" : undefined}
                onClick={() => setActive(item.id)}
              >
                {item.title}
              </a>
            </li>
          ))}
        </ul>
      </nav>
    </aside>
  );
}
