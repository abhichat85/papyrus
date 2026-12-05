"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import Slab from "@/components/Slab";

type Shape = { name: string; headings: number; tables: number; blocks: number; pages: number };

// What annual-report.pdf, the first sample, converts to. The model shows a
// real file's structure before the visitor has dropped one of their own.
const SAMPLE: Shape = { name: "annual-report.pdf", headings: 7, tables: 1, blocks: 5, pages: 3 };

/**
 * The model's floors. Headings, tables and pages come from the engine's
 * own count of what it recovered, so the model and the converter never
 * disagree (the renderer adds a title heading the engine did not find).
 * Text blocks are counted from the Markdown.
 */
function measure(name: string, markdown: string, recovered?: Record<string, number>): Shape {
  let headings = 0;
  let tables = 0;
  let blocks = 0;
  let pages = 0;
  let inFence = false;
  let inFrontmatter = false;
  let previous: "table" | "text" | "other" = "other";

  markdown.split("\n").forEach((raw, index) => {
    const line = raw.trimEnd();
    if (index === 0 && line === "---") {
      inFrontmatter = true;
      return;
    }
    if (inFrontmatter) {
      if (line === "---") inFrontmatter = false;
      return;
    }
    if (/^(```|~~~)/.test(line)) {
      if (!inFence) blocks += 1;
      inFence = !inFence;
      previous = "other";
      return;
    }
    if (inFence) return;
    if (line.startsWith("<!-- papyrus:page")) {
      pages += 1;
      previous = "other";
    } else if (/^#{1,6}\s/.test(line)) {
      headings += 1;
      previous = "other";
    } else if (line.startsWith("|")) {
      if (previous !== "table") tables += 1;
      previous = "table";
    } else if (line.trim()) {
      if (previous !== "text") blocks += 1;
      previous = "text";
    } else {
      previous = "other";
    }
  });
  return {
    name,
    headings: recovered?.headings ?? headings,
    tables: recovered?.tables ?? tables,
    blocks,
    pages: recovered?.pages ?? pages,
  };
}

const W = 168;
const H = 212;
const T = 7;

type Label = { key: string; text: string; count?: number; wood?: boolean; extra?: string };
type Placed = { key: string; ax: number; ay: number; lx: number; ly: number };

export default function CardModel() {
  const [shape, setShape] = useState<Shape>(SAMPLE);
  const [state, setState] = useState<"rest" | "solid" | "lift">("rest");
  const [reading, setReading] = useState<string | null>(null);
  const [held, setHeld] = useState<string | null>(null);
  const [run, setRun] = useState(0);
  const [placed, setPlaced] = useState<Placed[]>([]);

  const plateRef = useRef<HTMLElement>(null);
  const anchors = useRef<Record<string, HTMLSpanElement | null>>({});
  const labelRefs = useRef<Record<string, HTMLSpanElement | null>>({});
  const pending = useRef<Shape | null>(null);

  const apply = useCallback((next: Shape) => {
    pending.current = null;
    setHeld(null);
    setShape(next);
    setRun((n) => n + 1);
    setState("lift");
  }, []);

  useEffect(() => {
    // The model rests fully lifted from the first paint; the stepped lift
    // is kept for the moment a visitor converts a file of their own.
    const onBusy = (event: Event) => {
      setReading((event as CustomEvent<{ name: string }>).detail?.name ?? "file");
      setState("solid");
    };
    const onConverted = (event: Event) => {
      const detail = (
        event as CustomEvent<{ name: string; markdown: string; recovered?: Record<string, number> } | null>
      ).detail;
      setReading(null);
      if (!detail) {
        setState("rest");
        return;
      }
      const next = measure(detail.name, detail.markdown, detail.recovered);
      // On a phone the model sits below the converter. Hold the lift until
      // it is on screen, so the visitor actually sees their file lift.
      if (inView()) apply(next);
      else {
        pending.current = next;
        setHeld(next.name);
      }
    };
    // Measured, not assumed: the plate counts as seen once most of it is
    // inside the viewport.
    const inView = () => {
      const plate = plateRef.current;
      if (!plate) return true;
      const r = plate.getBoundingClientRect();
      const shown = Math.min(r.bottom, window.innerHeight) - Math.max(r.top, 0);
      return shown >= r.height * 0.45;
    };
    const release = () => {
      if (pending.current && inView()) apply(pending.current);
    };
    window.addEventListener("papyrus:busy", onBusy);
    window.addEventListener("papyrus:converted", onConverted);
    window.addEventListener("scroll", release, { passive: true });
    window.addEventListener("resize", release);
    const observer = new IntersectionObserver(release, { threshold: 0.45 });
    if (plateRef.current) observer.observe(plateRef.current);

    return () => {
      window.removeEventListener("papyrus:busy", onBusy);
      window.removeEventListener("papyrus:converted", onConverted);
      window.removeEventListener("scroll", release);
      window.removeEventListener("resize", release);
      observer.disconnect();
    };
  }, [apply]);

  const labels: Label[] = useMemo(
    () => [
      { key: "cap", text: "provenance", extra: " · sha256", wood: true },
      { key: "headings", text: shape.headings === 1 ? "heading" : "headings", count: shape.headings },
      { key: "tables", text: shape.tables === 1 ? "table" : "tables", count: shape.tables },
      { key: "text", text: shape.blocks === 1 ? "text block" : "text blocks", count: shape.blocks },
      { key: "source", text: "source file" },
    ],
    [shape],
  );

  // Labels live flat on the plate, outside the 3D scene, so perspective
  // cannot shift them and no floor can cover them. Each leader ends on an
  // anchor drawn on its own floor's right edge, measured every frame while
  // the floors move, so a label stays on its floor through the lift.
  const place = useCallback(() => {
    const plate = plateRef.current;
    if (!plate) return;
    const box = plate.getBoundingClientRect();
    const points = labels
      .map((label) => {
        const anchor = anchors.current[label.key];
        if (!anchor) return null;
        const r = anchor.getBoundingClientRect();
        return { key: label.key, ax: r.left - box.left, ay: r.top - box.top };
      })
      .filter((p): p is { key: string; ax: number; ay: number } => p !== null);
    if (!points.length) return;
    const column = Math.max(...points.map((p) => p.ax)) + 22;
    setPlaced(
      points.map((p) => {
        const width = labelRefs.current[p.key]?.offsetWidth ?? 120;
        // Never slide a label back over the pin it names.
        const lx = Math.max(p.ax + 14, Math.min(column, box.width - width - 10));
        return { ...p, lx, ly: p.ay };
      }),
    );
  }, [labels]);

  useLayoutEffect(() => {
    place();
    let frame = 0;
    const started = performance.now();
    const tick = () => {
      place();
      if (performance.now() - started < 1400) frame = requestAnimationFrame(tick);
    };
    if (state === "lift") frame = requestAnimationFrame(tick);
    const resize = new ResizeObserver(() => place());
    if (plateRef.current) resize.observe(plateRef.current);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
    };
  }, [place, state, run]);

  const summary =
    `Structure of ${shape.name}: ${shape.headings} headings, ${shape.tables} ` +
    `table${shape.tables === 1 ? "" : "s"}, ${shape.blocks} text blocks.`;

  const anchor = (key: string) => (
    <span
      className="anchor-point"
      ref={(el) => {
        anchors.current[key] = el;
      }}
    />
  );

  const floors = [
    { key: "text", count: shape.blocks },
    { key: "tables", count: shape.tables },
    { key: "headings", count: shape.headings },
  ];

  return (
    // A figure may not take role="img"; the drawing inside it does, and the caption stays a caption.
    <figure className="model-plate" ref={plateRef} data-state={state}>
      <div className="model-stage" role="img" aria-label={summary}>
        <div className="model" data-state={state} key={run}>
          <div className="model-shadow" />
          <Slab w={W} h={H} t={T * 2} tone="card" className="floor floor--source" attach={anchor("source")}>
            <span className="page-lines" />
          </Slab>
          {floors.map((floor, index) => (
            <Slab
              key={floor.key}
              w={W}
              h={H}
              t={T}
              z={`calc(${T * 2}px + ${index} * var(--card) + ${index + 1} * var(--lift) * var(--gap))`}
              className={`floor floor--${floor.key}`}
              attach={anchor(floor.key)}
            >
              <FloorFace kind={floor.key} count={floor.count} />
            </Slab>
          ))}
          <Slab
            w={W}
            h={H}
            t={T}
            tone="wood"
            z={`calc(${T * 2}px + 3 * var(--card) + 4 * var(--lift) * var(--gap))`}
            className="floor floor--cap"
            attach={anchor("cap")}
          >
            <span className="cap-lines" />
          </Slab>
        </div>
      </div>
      <div className="model-labels" aria-hidden="true">
        {labels.map((label) => {
          const at = placed.find((p) => p.key === label.key);
          return (
            <span key={label.key} className="model-label-row" data-placed={at ? "true" : "false"}>
              {at && (
                <span
                  className="leader"
                  style={{ left: at.ax, top: at.ay, width: Math.max(0, at.lx - at.ax) }}
                />
              )}
              <span
                className={`tag${label.wood ? " tag--wood" : ""}`}
                ref={(el) => {
                  labelRefs.current[label.key] = el;
                }}
                style={at ? { left: at.lx, top: at.ly } : undefined}
              >
                {label.count !== undefined && <b>{label.count.toLocaleString()}</b>} {label.text}
                {label.extra && <span className="tag-extra">{label.extra}</span>}
              </span>
            </span>
          );
        })}
      </div>
      <figcaption className="model-caption">
        {reading ? (
          <>reading {reading}…</>
        ) : held ? (
          <>{held} · converted</>
        ) : (
          <>
            {shape === SAMPLE ? "sample · " : ""}
            {shape.name}
            {shape.pages ? ` · ${shape.pages} page${shape.pages === 1 ? "" : "s"}` : ""}
          </>
        )}
      </figcaption>
    </figure>
  );
}

/** The top face of a floor draws what that floor holds, up to a few. */
function FloorFace({ kind, count }: { kind: string; count: number }) {
  if (count === 0) return <span className="face-empty" />;
  if (kind === "headings") {
    return (
      <span className="face face--headings">
        {Array.from({ length: Math.min(count, 6) }, (_, i) => (
          <i key={i} style={{ width: `${88 - (i % 3) * 22}%` }} />
        ))}
      </span>
    );
  }
  if (kind === "tables") {
    return (
      <span className="face face--tables">
        {Array.from({ length: Math.min(count, 3) }, (_, i) => (
          <i key={i} />
        ))}
      </span>
    );
  }
  return (
    <span className="face face--text">
      {Array.from({ length: Math.min(count, 7) }, (_, i) => (
        <i key={i} />
      ))}
    </span>
  );
}
