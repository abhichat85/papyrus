/**
 * Tests only: a WebSocket-to-TCP proxy, so Neon's serverless driver (which
 * speaks to Neon over WebSockets) can reach a plain local Postgres. It is
 * the stand-in for Neon's own `wsproxy`; production talks to Neon and never
 * runs this. db.ts uses it when PAPYRUS_DB_WS_PROXY names it.
 *
 * Listens on 127.0.0.1 only and forwards only to loopback Postgres
 * addresses, so it can't be used to reach anything else.
 *
 * Run it on its own (Playwright's webServer does):
 *   node --experimental-strip-types e2e/fixtures/db-proxy.ts 54330
 */
import { createConnection } from "node:net";
import { createServer, type Server } from "node:http";
import { WebSocketServer } from "ws";

const LOOPBACK = new Set(["127.0.0.1", "localhost", "::1"]);

/** Starts the proxy on `port` (0 picks a free one); resolves with the server and its port. */
export function startDbProxy(port = 0): Promise<{ server: Server; port: number }> {
  const server = createServer((_request, response) => {
    // A plain GET answers 200, so a readiness check can see the proxy is up.
    response.writeHead(200, { "content-type": "text/plain" }).end("db proxy\n");
  });
  const wss = new WebSocketServer({ server });
  wss.on("connection", (socket, request) => {
    const address = new URL(request.url ?? "/", "http://proxy").searchParams.get("address") ?? "";
    const split = address.lastIndexOf(":");
    const host = address.slice(0, split).replace(/^\[|\]$/g, "");
    const target = Number(address.slice(split + 1));
    if (split < 0 || !LOOPBACK.has(host) || !Number.isInteger(target)) {
      socket.close(1008, "loopback Postgres only");
      return;
    }
    const tcp = createConnection({ host, port: target });
    tcp.on("data", (chunk) => socket.send(chunk));
    tcp.on("close", () => socket.close());
    tcp.on("error", () => socket.close());
    socket.on("message", (data) => tcp.write(data as Buffer));
    socket.on("close", () => tcp.end());
    socket.on("error", () => tcp.destroy());
  });
  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, "127.0.0.1", () => {
      const bound = server.address();
      resolve({ server, port: typeof bound === "object" && bound ? bound.port : port });
    });
  });
}

if (process.argv[1]?.endsWith("db-proxy.ts")) {
  const { port } = await startDbProxy(Number(process.argv[2] ?? 54330));
  console.log(`db proxy on 127.0.0.1:${port}`);
}
