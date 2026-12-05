import { llms } from "fumadocs-core/source";
import { docs } from "@/.source/server";
import { createDocsSource } from "./tree";
import { renderLlmsIndex } from "./llms";
import { SITE_URL } from "./site";

export const source = createDocsSource(
  docs.toFumadocsSource().files.filter((file) => file.type === "page"),
);

/** `/<page>.md` (Copy as Markdown) and `/llms-full.txt`: each page as Markdown (Fumadocs keeps its H1). */
export const docsLlms = llms(source, {
  renderPage: (page) => page.data.getText("processed"),
});

export function llmsIndex(): Promise<string> {
  return renderLlmsIndex(source, SITE_URL);
}
