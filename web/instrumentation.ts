import { OTLPLogExporter } from "@opentelemetry/exporter-logs-otlp-http";
import { resourceFromAttributes } from "@opentelemetry/resources";
import { BatchLogRecordProcessor, LoggerProvider } from "@opentelemetry/sdk-logs";

const token = process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN?.trim();
const host = process.env.NEXT_PUBLIC_POSTHOG_HOST?.trim();

function warnMissingConfiguration(variable: string) {
  if (process.env.NODE_ENV !== "production") {
    console.warn(
      `${variable} variable required by PostHog is missing or un-configured, this causes events to be silently missed. This error stops appearing once ${variable} is configured`,
    );
  }
}

function createLoggerProvider(): LoggerProvider | null {
  if (!token) {
    warnMissingConfiguration("NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN");
    return null;
  }
  if (!host) {
    warnMissingConfiguration("NEXT_PUBLIC_POSTHOG_HOST");
    return null;
  }

  try {
    return new LoggerProvider({
      resource: resourceFromAttributes({ "service.name": "papyrus-web" }),
      processors: [
        new BatchLogRecordProcessor({
          exporter: new OTLPLogExporter({
            url: new URL("/i/v1/logs", host).toString(),
            headers: {
              Authorization: `Bearer ${token}`,
              "Content-Type": "application/json",
            },
          }),
        }),
      ],
    });
  } catch {
    warnMissingConfiguration("NEXT_PUBLIC_POSTHOG_HOST");
    return null;
  }
}

// This provider is deliberately not registered globally: only log records
// emitted through this dedicated logger leave the application.
export const posthogLogProvider = createLoggerProvider();
export const posthogLogger = posthogLogProvider?.getLogger("papyrus-web.posthog");

export function flushPostHogLogs(): Promise<void> {
  return posthogLogProvider?.forceFlush().catch(() => {}) ?? Promise.resolve();
}

export function register() {
  // Next.js loads this instrumentation module for Node.js route handlers.
}
