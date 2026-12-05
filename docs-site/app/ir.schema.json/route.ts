import schema from "../../../docs/ir.schema.json";

// The IR's JSON Schema (docs/ir.schema.json), served at build time so the
// IR page's link stays on the docs site.
export const dynamic = "force-static";

export function GET() {
  return new Response(`${JSON.stringify(schema, null, 2)}\n`, {
    headers: { "Content-Type": "application/schema+json; charset=utf-8" },
  });
}
