import type { ReactNode } from "react";

/**
 * A section cut from one sheet of board: a raised sheet with a visible
 * cut edge, its label in the margin rail, and registration marks at the
 * corners like a cutting mat.
 */
export default function Frame({
  id,
  rail,
  title,
  lede,
  children,
  tone = "raised",
}: {
  id?: string;
  rail: string;
  title: ReactNode;
  lede?: ReactNode;
  children: ReactNode;
  tone?: "raised" | "sunk";
}) {
  return (
    <section id={id} className="fsection">
      <div className="shell band sheet">
        <p className="plate">{rail}</p>
        <div className={`frame frame--${tone}`}>
          <span className="frame-mark frame-mark--tl" aria-hidden="true" />
          <span className="frame-mark frame-mark--tr" aria-hidden="true" />
          <span className="frame-mark frame-mark--bl" aria-hidden="true" />
          <span className="frame-mark frame-mark--br" aria-hidden="true" />
          <div className="frame-head">
            <h2>{title}</h2>
            {lede ? <p className="lede">{lede}</p> : null}
          </div>
          {children}
        </div>
      </div>
    </section>
  );
}
