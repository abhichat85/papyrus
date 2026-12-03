import type { ReactNode } from "react";
import Slab from "@/components/Slab";

/**
 * The pipeline drawn as the objects it handles, one per stage, all cut
 * from the same card: raw bytes as a single sheet, the parsers as a
 * fanned stack, the Document IR as the one basswood block everything
 * meets at, the render as a printed sheet, and chunks as the sheet cut
 * into pieces.
 */
export default function StageObject({ stage }: { stage: string }) {
  return (
    <div className="iso">
      <div className="iso-ground" aria-hidden="true">
        {OBJECTS[stage] ?? null}
      </div>
      <span className="iso-key">{stage}</span>
    </div>
  );
}

const SHEET = { w: 92, h: 116 };

const OBJECTS: Record<string, ReactNode> = {
  bytes: (
    <Slab w={SHEET.w} h={SHEET.h} t={3}>
      <span className="face-bytes" />
    </Slab>
  ),
  parse: (
    <>
      {[0, 1, 2, 3, 4].map((i) => (
        <Slab key={i} w={SHEET.w} h={SHEET.h} t={3} x={i * 5} y={-i * 5} z={`${i * 7}px`}>
          {i === 4 ? <span className="face-lines" /> : null}
        </Slab>
      ))}
    </>
  ),
  ir: (
    <Slab w={SHEET.w} h={SHEET.h} t={30} tone="wood">
      <span className="face-grooves" />
    </Slab>
  ),
  render: (
    <Slab w={SHEET.w} h={SHEET.h} t={3}>
      <span className="face-markdown">
        <i className="md-h" />
        <i />
        <i />
        <i className="md-t" />
        <i />
      </span>
    </Slab>
  ),
  chunk: (
    <>
      {[0, 1, 2].map((i) => (
        <Slab key={i} w={SHEET.w} h={32} t={3} y={i * 42} z={`${(2 - i) * 4}px`}>
          <span className="face-lines face-lines--short" />
        </Slab>
      ))}
    </>
  ),
};
