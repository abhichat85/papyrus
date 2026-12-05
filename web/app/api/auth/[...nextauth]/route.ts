import type { NextRequest } from "next/server";
import { handlers } from "@/auth";
import { authConfigured } from "@/lib/server/auth-setup";

// Auth.js's sign-in, callback, session and sign-out endpoints. Where sign-in
// isn't configured they answer 404, rather than Auth.js's configuration error.
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const off = () => Response.json({ error: "Sign-in isn't configured here.", code: "not_found" }, { status: 404 });

export function GET(request: NextRequest) {
  return authConfigured() ? handlers.GET(request) : off();
}

export function POST(request: NextRequest) {
  return authConfigured() ? handlers.POST(request) : off();
}
