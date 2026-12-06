import { ImageResponse } from "next/og";

/**
 * The format and tool pages' link previews, in the root preview's lettering
 * (app/opengraph-image.tsx): a two-line claim, the extensions (or tools) it
 * covers, and three plain facts.
 */
export const OG_SIZE = { width: 1200, height: 630 };

const VELLUM = "#eff0ea";
const INK = "#171a1d";
const INK_SOFT = "#5d646c";
const CINNABAR = "#be3a24";
const LAPIS = "#1f3fa8";
const RULE = "rgba(23,26,29,0.14)";

const POINTS = ["Structure preserved", "No LLM in the path", "Uploads never stored"];

export function ogCard({ first, second, chips, points = POINTS }: { first: string; second: string; chips: string[]; points?: string[] }) {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          background: VELLUM,
          color: INK,
          fontFamily: "monospace",
          padding: "60px 64px",
        }}
      >
        <div style={{ display: "flex", flexDirection: "column" }}>
          <span style={{ fontSize: 26, color: INK_SOFT, letterSpacing: "0.16em" }}>PAPYRUS</span>
          <span style={{ fontSize: 86, fontWeight: 700, letterSpacing: "-0.035em", marginTop: 26 }}>{first}</span>
          <span style={{ fontSize: 86, fontWeight: 700, letterSpacing: "-0.035em", color: LAPIS }}>{second}</span>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, maxWidth: 1000 }}>
          {chips.map((chip) => (
            <span key={chip} style={{ fontSize: 20, color: INK_SOFT, border: `1px solid ${RULE}`, padding: "5px 12px" }}>
              {chip}
            </span>
          ))}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 30, fontSize: 22, color: INK }}>
          {points.map((point) => (
            <span key={point} style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span style={{ width: 9, height: 9, background: CINNABAR }} />
              {point}
            </span>
          ))}
        </div>
      </div>
    ),
    OG_SIZE,
  );
}
