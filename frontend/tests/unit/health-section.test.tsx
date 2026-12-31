// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import "@testing-library/jest-dom/vitest";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HealthSection } from "@/features/health";
import en from "../../locales/en.json";

// The API answers with these bodies; the page only reads the status and the error code.
function json(status: number, body: object): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

const working = () => json(200, { api: "ok", database: "ok" });
const databaseDown = () =>
  json(503, { error: { code: "DATABASE_UNAVAILABLE", message: "down", details: [] } });
const unknownError = () =>
  json(500, { error: { code: "INTERNAL_ERROR", message: "inside", details: [] } });

function renderSection() {
  const queryClient = new QueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <NextIntlClientProvider locale="en" messages={en}>
        <HealthSection />
      </NextIntlClientProvider>
    </QueryClientProvider>,
  );
}

const status = () => screen.getByRole("status");
const checkAgain = () => screen.getByRole("button", { name: en.Health.checkAgain });

describe("health section", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  });

  it("shows loading and then working", async () => {
    fetchMock.mockResolvedValue(working());
    renderSection();

    expect(status()).toHaveTextContent(en.Health.loading);
    await waitFor(() => expect(status()).toHaveTextContent(en.Health.working));
  });

  it("shows the database state and can retry", async () => {
    fetchMock.mockResolvedValueOnce(databaseDown()).mockResolvedValueOnce(working());
    renderSection();

    await waitFor(() => expect(status()).toHaveTextContent(en.Health.databaseDown));
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await userEvent.click(checkAgain());
    await waitFor(() => expect(status()).toHaveTextContent(en.Health.working));
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("shows the API state when no response arrives", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    renderSection();

    await waitFor(() => expect(status()).toHaveTextContent(en.Health.apiDown));
    expect(status()).not.toHaveTextContent(en.Health.databaseDown);
  });

  it("shows the generic state for an unknown error and never the raw response", async () => {
    fetchMock.mockResolvedValue(unknownError());
    renderSection();

    await waitFor(() => expect(status()).toHaveTextContent(en.Health.unknownError));
    expect(document.body.textContent).not.toContain("inside");
  });

  it("says the API does not answer after the time limit, without waiting for it", async () => {
    // The time limit is a real timer of the browser: it is replaced by one that has already run out.
    vi.spyOn(AbortSignal, "timeout").mockImplementation(() => {
      const limit = new AbortController();
      limit.abort(new DOMException("time limit", "TimeoutError"));
      return limit.signal;
    });
    fetchMock.mockImplementation(
      (_request: Request, init?: RequestInit) =>
        new Promise((_resolve, reject) => {
          if (init?.signal?.aborted) reject(init.signal.reason);
        }),
    );
    renderSection();

    await waitFor(() => expect(status()).toHaveTextContent(en.Health.apiDown));
    vi.restoreAllMocks();
  });

  it("keeps the focus on the button while it checks again", async () => {
    fetchMock.mockResolvedValueOnce(databaseDown()).mockReturnValueOnce(new Promise(() => {}));
    renderSection();

    await waitFor(() => expect(status()).toHaveTextContent(en.Health.databaseDown));
    checkAgain().focus();
    await userEvent.click(checkAgain());

    await waitFor(() => expect(checkAgain()).toHaveAttribute("aria-disabled", "true"));
    expect(checkAgain()).toHaveFocus();
    expect(checkAgain()).toHaveAttribute("data-disabled");
  });
});
