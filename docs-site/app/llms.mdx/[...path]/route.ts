import { docsLlms } from "@/lib/source";

// `/<page>.md` is rewritten here (next.config.ts): the page as Markdown,
// for "Copy as Markdown" and for agents.
export const dynamic = "force-static";
export const dynamicParams = false;

export async function GET(_req: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  return (await docsLlms.serve(`/${path.join("/")}`)) ?? new Response(null, { status: 404 });
}

export async function generateStaticParams() {
  const params: { path: string[] }[] = [];
  for (const file of await docsLlms.files()) {
    if (!/^\/llms(-full)?\.txt$/.test(file)) params.push({ path: decodeURI(file).slice(1).split("/") });
  }
  return params;
}
