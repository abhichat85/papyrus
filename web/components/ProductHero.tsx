import type { ReactNode } from "react";
import ExplodedModel, { type Floor } from "@/components/ExplodedModel";
import Ico, { type IconName } from "@/components/Ico";

/** The product-page opening: the claim and its one action on the left, the product pulled apart on the right. */
export default function ProductHero({
  product,
  title,
  lede,
  action,
  floors,
  caption,
  surfaces,
}: {
  product: string;
  title: ReactNode;
  lede: ReactNode;
  action: ReactNode;
  floors: Floor[];
  caption: string;
  /** Shortcuts to the "ways in" panel below, shown under the action. */
  surfaces?: { label: string; href: string; icon: IconName }[];
}) {
  return (
    <header className="phero shell" aria-label={product}>
      <div className="phero-copy">
        <h1 className="display phero-title">{title}</h1>
        <p className="lede">{lede}</p>
        <div className="phero-action">
          {action}
          {surfaces?.length ? (
            <ul className="phero-surfaces" aria-label="Ways in">
              {surfaces.map((surface) => (
                <li key={surface.href}>
                  <a href={surface.href}>
                    <Ico name={surface.icon} />
                    {surface.label}
                  </a>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </div>
      <div className="phero-model">
        <ExplodedModel floors={floors} caption={caption} />
      </div>
    </header>
  );
}
