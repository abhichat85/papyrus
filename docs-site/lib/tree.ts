import { loader, type MetaData, type PageData, type VirtualFile } from "fumadocs-core/source";
import rootMeta from "@/content/meta.json";
import guidesMeta from "@/content/guides/meta.json";
import { slugsOf } from "./slugs";

/**
 * The sidebar's sections and order live here (content/meta.json), not in
 * docs/, so the canonical Markdown stays untouched. They are added to the
 * pages as virtual meta files.
 */
export const META_FILES: VirtualFile<{ pageData: PageData; metaData: MetaData }>[] = [
  { type: "meta", path: "meta.json", data: rootMeta },
  { type: "meta", path: "guides/meta.json", data: guidesMeta },
];

/** The docs loader: pages at `/<lowercase slug>`, with the sections above. */
export function createDocsSource<P extends PageData>(pages: { type: "page"; path: string; data: P; absolutePath?: string }[]) {
  return loader({
    baseUrl: "/",
    source: { files: [...pages, ...META_FILES] as VirtualFile<{ pageData: P; metaData: MetaData }>[] },
    slugs: (file) => slugsOf(file.path),
  });
}
