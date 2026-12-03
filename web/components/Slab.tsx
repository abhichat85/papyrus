import type { CSSProperties, ReactNode } from "react";

/**
 * One piece of white card, cut and stood on the board: a lit top face,
 * a front edge facing the viewer and a side edge turned from the light.
 * Every 3D object on the page is assembled from these, so the light,
 * the ink line and the card thickness are the same everywhere.
 *
 * Position and size come in as CSS variables so a parent can animate
 * them (the hero model lifts its floors by changing --z).
 */
export default function Slab({
  w,
  h,
  t,
  x = 0,
  y = 0,
  z = "0px",
  tone = "card",
  className,
  children,
  attach,
}: {
  w: number;
  h: number;
  t: number;
  x?: number;
  y?: number;
  z?: string;
  tone?: "card" | "wood";
  className?: string;
  children?: ReactNode;
  /** Rendered beside the faces rather than on one, so it keeps its own 3D. */
  attach?: ReactNode;
}) {
  const style = {
    "--w": `${w}px`,
    "--h": `${h}px`,
    "--t": `${t}px`,
    "--x": `${x}px`,
    "--y": `${y}px`,
    "--z": z,
  } as CSSProperties;
  return (
    <div className={`slab slab--${tone}${className ? ` ${className}` : ""}`} style={style}>
      <div className="slab-front" />
      <div className="slab-side" />
      <div className="slab-top">{children}</div>
      {attach}
    </div>
  );
}
