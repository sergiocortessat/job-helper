import { client } from "./generated/client.gen";

export const TIME_LIMIT_MS = 10_000;

/** `fetch` with a time limit. The request still ends when TanStack Query cancels it. */
function fetchWithTimeLimit(request: RequestInfo | URL) {
  const { signal } = request as Request;
  return fetch(request, {
    signal: AbortSignal.any([signal, AbortSignal.timeout(TIME_LIMIT_MS)]),
  });
}

// The browser calls the API directly. NEXT_PUBLIC_ values are fixed when the app is built.
client.setConfig({
  baseUrl: process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000",
  fetch: fetchWithTimeLimit,
});

export { client as apiClient };
