"use client";

import { useEffect, useRef, useState } from "react";
import Slab from "@/components/Slab";

export type Floor = {
  /** Rail label, short: "your file". */
  label: string;
  /** One line under the label. */
  note: string;
  /** What the floor's top face shows. */
  face: "bytes" | "lines" | "grooves" | "markdown" | "json" | "key" | "drop";
  wood?: boolean;
};

const W = 176;
const H = 214;

/**
 * A product drawn as the card model pulled apart: one floor per stage,
 * bottom to top, on the green mat, with the stages named in the margin
 * rail. On first view the floors step apart one card thickness at a
 * time; pointing at a rail label lifts its floor.
 */
export default function ExplodedModel({ floors, caption }: { floors: Floor[]; caption: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<"rest" | "lift">("rest");
  const [active, setActive] = useState<number | null>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setState("lift");
      return;
    }
    const seen = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setState("lift");
          seen.disconnect();
        }
      },
      { threshold: 0.35 },
    );
    seen.observe(node);
    return () => seen.disconnect();
  }, []);

  return (
    <figure className="xplate" ref={ref}>
      <div className="xstage" aria-hidden="true">
        <div className="xmodel" data-state={state}>
          <div className="model-shadow" />
          {floors.map((floor, i) => (
            <div
              key={floor.label}
              className="xfloor"
              data-active={active === i ? "true" : undefined}
              style={{ "--i": i } as React.CSSProperties}
            >
              <Slab w={W} h={H} t={floor.wood ? 18 : 6} tone={floor.wood ? "wood" : "card"}>
                <span className={`xface xface--${floor.face}`}>
                  {floor.face === "lines" || floor.face === "markdown" || floor.face === "json"
                    ? Array.from({ length: 6 }, (_, k) => <i key={k} />)
                    : null}
                </span>
              </Slab>
            </div>
          ))}
        </div>
      </div>
      <ol className="xrail">
        {[...floors].reverse().map((floor) => {
          const i = floors.indexOf(floor);
          return (
            <li
              key={floor.label}
              data-wood={floor.wood ? "true" : undefined}
              onPointerEnter={() => setActive(i)}
              onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
              tabIndex={0}
            >
              <span className="xrail-label">{floor.label}</span>
              <span className="xrail-note">{floor.note}</span>
            </li>
          );
        })}
      </ol>
      <figcaption className="model-caption">{caption}</figcaption>
    </figure>
  );
}
