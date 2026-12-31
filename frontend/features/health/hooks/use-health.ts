"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/lib/api/client";
import { checkHealthHealthGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";

const TIME_LIMIT_MS = 10_000;

/** `fetch` with a time limit. The request still ends when TanStack Query cancels it. */
function fetchWithTimeLimit(request: RequestInfo | URL) {
  const { signal } = request as Request;
  return fetch(request, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(TIME_LIMIT_MS)]),
  });
}

export type HealthStatus = "loading" | "working" | "databaseDown" | "apiDown" | "unknownError";

export function useHealth() {
  const { isPending, isError, isFetching, error, refetch } = useQuery({
    ...checkHealthHealthGetOptions({ client: apiClient, fetch: fetchWithTimeLimit }),
    // Show an error at once; the person decides when to try again.
    retry: false,
    // The API is on this machine, so ask even when the browser says it is offline.
    networkMode: "always",
  });

  let status: HealthStatus = "working";
  if (isPending) {
    status = "loading";
  } else if (isError) {
    status = statusOfError(error);
  }

  return { status, isFetching, checkAgain: () => refetch() };
}

/**
 * The client throws the body of an error response. When no response arrives, `fetch` throws a
 * TypeError, or a TimeoutError after the time limit.
 */
function statusOfError(error: unknown): HealthStatus {
  if (error instanceof TypeError || (error as Error | null)?.name === "TimeoutError") {
    return "apiDown";
  }
  const code = (error as { error?: { code?: unknown } } | null)?.error?.code;
  return code === "DATABASE_UNAVAILABLE" ? "databaseDown" : "unknownError";
}
