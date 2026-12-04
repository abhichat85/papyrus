"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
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

type Pin = { x: number; y: number; ly: number };

/** Label heights that keep the pin's order but never closer than `gap`. */
function spread(ys: number[], gap: number, top: number, bottom: number): number[] {
  const order = ys.map((y, i) => ({ y, i })).sort((a, b) => a.y - b.y);
  const placed = order.map((item) => item.y);
  for (let k = 1; k < placed.length; k++) placed[k] = Math.max(placed[k]!, placed[k - 1]! + gap);
  const overflow = (placed[placed.length - 1] ?? 0) - bottom;
  if (overflow > 0) for (let k = 0; k < placed.length; k++) placed[k]! -= overflow;
  for (let k = 0; k < placed.length; k++) placed[k] = Math.max(placed[k]!, top + k * gap);
  const out = new Array<number>(ys.length);
  order.forEach((item, k) => (out[item.i] = placed[k]!));
  return out;
}

/**
 * A product drawn as the card model pulled apart: one floor per stage,
 * bottom to top, on the green mat. The floors rest apart; once the page
 * is interactive and the plate comes into view they collapse and step
 * apart again, one card thickness at a time. Each stage is named in the
 * margin rail, pinned to its floor's front-right corner by a leader.
 */
export default function ExplodedModel({ floors, caption }: { floors: Floor[]; caption: string }) {
  const plate = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<"rest" | "lift">("rest");
  const [active, setActive] = useState<number | null>(null);
  const [pins, setPins] = useState<(Pin | null)[]>([]);
  const [railX, setRailX] = useState(0);

  const measure = useCallback(() => {
    const root = plate.current;
    if (!root) return;
    const box = root.getBoundingClientRect();
    // A marker sits on each floor's front-right corner, so its projected
    // position is the drawn corner, not a corner of the bounding box.
    const marks = root.querySelectorAll<HTMLElement>(".xfloor .xpin");
    const raw = [...marks].map((mark) => {
      const r = mark.getBoundingClientRect();
      return r.width ? { x: r.left + r.width / 2 - box.left, y: r.top + r.height / 2 - box.top } : null;
    });
    const ys = spread(
      raw.map((pin) => pin?.y ?? 0),
      66,
      32,
      box.height - 64,
    );
    setPins(raw.map((pin, i) => (pin ? { ...pin, ly: ys[i]! } : null)));
    setRailX(box.width - 214);
  }, []);

  useLayoutEffect(() => {
    measure();
  }, [measure]);

  useEffect(() => {
    const node = plate.current;
    if (!node) return;
    const onResize = () => measure();
    window.addEventListener("resize", onResize);
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return () => window.removeEventListener("resize", onResize);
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
    return () => {
      seen.disconnect();
      window.removeEventListener("resize", onResize);
    };
  }, [measure]);

  // Re-pin once the floors have settled.
  useEffect(() => {
    const model = plate.current?.querySelector(".xmodel");
    if (!model) return;
    model.addEventListener("animationend", measure);
    return () => model.removeEventListener("animationend", measure);
  }, [measure]);

  const order = floors.map((floor, i) => ({ floor, i })).reverse();

  return (
    <figure className="xplate" ref={plate}>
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
              <Slab w={W} h={H} t={floor.wood ? 14 : 6} tone={floor.wood ? "wood" : "card"}>
                <span className={`xface xface--${floor.face}`}>
                  {floor.face === "lines" || floor.face === "markdown" || floor.face === "json"
                    ? Array.from({ length: 6 }, (_, k) => <i key={k} />)
                    : null}
                </span>
                <i className="xpin" />
              </Slab>
            </div>
          ))}
        </div>
      </div>

      <svg className="xleaders" aria-hidden="true">
        {order.map(({ floor, i }) => {
          const pin = pins[i];
          if (!pin) return null;
          return (
            <g key={floor.label} data-active={active === i ? "true" : undefined}>
              <polyline points={`${pin.x},${pin.y} ${Math.max(pin.x + 14, railX - 22)},${pin.y} ${railX - 6},${pin.ly}`} />
              <circle cx={pin.x} cy={pin.y} r="3.5" />
            </g>
          );
        })}
      </svg>

      <ol className="xrail">
        {order.map(({ floor, i }) => {
          const pin = pins[i];
          return (
            <li
              key={floor.label}
              data-wood={floor.wood ? "true" : undefined}
              data-pinned={pin ? "true" : undefined}
              style={pin ? ({ "--y": `${pin.ly}px` } as React.CSSProperties) : undefined}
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
