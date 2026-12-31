import { afterEach, describe, expect, it, vi } from "vitest";
import { apiClient } from "@/lib/api/client";

afterEach(() => vi.unstubAllGlobals());

describe("API client time limit", () => {
  it("stops a request with no answer after 10 seconds", { timeout: 20_000 }, async () => {
    // A fetch that never answers and ends only when its signal aborts.
    vi.stubGlobal(
      "fetch",
      (_request: Request, init: RequestInit) =>
        new Promise((_, reject) => {
          // The client passes its own signal in the second argument of fetch.
          const signal = init.signal as AbortSignal;
          signal.addEventListener("abort", () => reject(signal.reason));
        }),
    );
    const fetchWithLimit = apiClient.getConfig().fetch;
    if (!fetchWithLimit) throw new Error("the client has no fetch");

    const started = Date.now();
    const outcome = await fetchWithLimit(new Request("http://127.0.0.1:8000/resumes")).catch(
      (error: Error) => error,
    );
    const elapsed = Date.now() - started;

    expect(outcome).toMatchObject({ name: "TimeoutError" });
    expect(elapsed).toBeGreaterThanOrEqual(9_500);
    expect(elapsed).toBeLessThan(12_000);
  });

  it("stops a request at once when the caller cancels it", async () => {
    vi.stubGlobal(
      "fetch",
      (_request: Request, init: RequestInit) =>
        new Promise((_, reject) => {
          // The client passes its own signal in the second argument of fetch.
          const signal = init.signal as AbortSignal;
          signal.addEventListener("abort", () => reject(signal.reason));
        }),
    );
    const fetchWithLimit = apiClient.getConfig().fetch;
    if (!fetchWithLimit) throw new Error("the client has no fetch");
    const controller = new AbortController();

    const pending = fetchWithLimit(
      new Request("http://127.0.0.1:8000/resumes", { signal: controller.signal }),
    ).catch((error: Error) => error);
    controller.abort();

    expect(await pending).toMatchObject({ name: "AbortError" });
  });
});
