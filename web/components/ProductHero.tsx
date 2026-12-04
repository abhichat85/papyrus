import type { ReactNode } from "react";
import ExplodedModel, { type Floor } from "@/components/ExplodedModel";

/** The product-page opening: the claim and its one action on the left, the product pulled apart on the right. */
export default function ProductHero({
  product,
  title,
  lede,
  action,
  floors,
  caption,
}: {
  product: string;
  title: ReactNode;
  lede: ReactNode;
  action: ReactNode;
  floors: Floor[];
  caption: string;
}) {
  return (
    <header className="phero shell" aria-label={product}>
      <div className="phero-copy">
        <h1 className="display phero-title">{title}</h1>
        <p className="lede">{lede}</p>
        <div className="phero-action">{action}</div>
      </div>
      <div className="phero-model">
        <ExplodedModel floors={floors} caption={caption} />
      </div>
    </header>
  );
}
