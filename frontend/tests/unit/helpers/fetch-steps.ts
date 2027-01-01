import { type Mock, vi } from "vitest";

// One answer per request. The last one repeats when the requests run out.
export type Step = (() => Response | Promise<Response>) | Error | "never";

/** Replaces `fetch`. Each request gets the next step; `never` keeps it waiting. */
export function serve(...steps: Step[]): Mock {
  const fetchMock = vi.fn(() => {
    const step = (steps.length > 1 ? steps.shift() : steps[0]) ?? "never";
    if (step === "never") return new Promise<Response>(() => {});
    if (step instanceof Error) return Promise.reject(step);
    return Promise.resolve(step());
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

export const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });

/** The method and path of each request that `fetch` received. */
export function requestsOf(fetchMock: Mock): { method: string; path: string }[] {
  return fetchMock.mock.calls.map(([input, init]) => requestOf(input, init));
}

/** The requests that change something, such as a save or an import. */
export function writesOf(fetchMock: Mock): { method: string; path: string }[] {
  return requestsOf(fetchMock).filter(({ method }) => method !== "GET");
}

/** An answer that arrives when the test says so. */
export function deferred() {
  let answer: (response: Response) => void = () => {};
  const response = new Promise<Response>((resolve) => {
    answer = resolve;
  });
  return { response: () => response, answer };
}

/**
 * Answers by method and path, such as `GET /resumes/resume-1`. A list of steps is used in order,
 * and its last one repeats. A path with no step fails the request, so a test sees it.
 */
export function routes(table: Record<string, Step | Step[]>): Mock {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const { method, path } = requestOf(input, init);
    const key = `${method} ${path}`;
    const entry = table[key];
    if (!entry) return Promise.reject(new Error(`no answer for ${key}`));
    const steps = Array.isArray(entry) ? entry : [entry];
    const step = steps.length > 1 ? steps.shift() : steps[0];
    if (step === "never") return new Promise<Response>(() => {});
    if (step instanceof Error) return Promise.reject(step);
    return Promise.resolve(step?.());
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function requestOf(input: RequestInfo | URL, init?: RequestInit) {
  const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
  const method =
    init?.method ?? (typeof input === "string" || input instanceof URL ? "GET" : input.method);
  return { method, path: new URL(url).pathname };
}
