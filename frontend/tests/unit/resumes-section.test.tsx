// @vitest-environment jsdom
import { onlineManager } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ResumesSection } from "@/features/resumes";
import { QueryProvider } from "@/providers/query-provider";
import en from "../../locales/en.json" with { type: "json" };

vi.mock("@/lib/i18n/navigation", async () => {
  const React = await import("react");
  return {
    Link: ({ href, children, ...props }: { href: string; children: ReactNode }) =>
      React.createElement("a", { href, ...props }, children),
    usePathname: () => "/cvs",
  };
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

// One answer per request. The last one repeats when the requests run out.
type Step = (() => Response) | Error | "never";

function serve(...steps: Step[]) {
  const fetchMock = vi.fn(() => {
    const step = (steps.length > 1 ? steps.shift() : steps[0]) ?? "never";
    if (step === "never") return new Promise<Response>(() => {});
    if (step instanceof Error) return Promise.reject(step);
    return Promise.resolve(step());
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });

const list =
  (...names: string[]) =>
  () =>
    json(
      200,
      names.map((name, index) => ({
        id: `id-${index}`,
        name,
        version: 1,
        updated_at: "2026-12-30T12:00:00Z",
      })),
    );

function renderSection() {
  return render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryProvider>
        <ResumesSection />
      </QueryProvider>
    </NextIntlClientProvider>,
  );
}

const heading = () => screen.getByRole("heading", { level: 1 });
const rows = () => Array.from(document.querySelectorAll("main li"));
const tryAgain = () => screen.getByRole("button", { name: en.CvsPage.tryAgain });

describe("CVs section: the title", () => {
  it.each([
    ["no CVs", [], "No saved CVs yet"],
    ["one CV", ["Alpha"], "1 saved CV"],
    ["two CVs", ["Alpha", "Beta"], "2 saved CVs"],
  ])("says %s in the title", async (_case, names, title) => {
    serve(list(...names));
    renderSection();

    await waitFor(() => expect(heading().textContent).toBe(title));
  });

  it("shows 'Your CVs' with no number while loading", () => {
    serve("never");
    renderSection();

    expect(heading().textContent).toBe(en.CvsPage.pendingTitle);
    expect(screen.getByRole("status").textContent).toContain(en.CvsPage.loading);
  });

  it("shows 'Your CVs' with no number when the API does not answer", async () => {
    serve(new TypeError("Failed to fetch"));
    renderSection();

    await screen.findByText(en.CvsPage.errors.apiDown.title);
    expect(heading().textContent).toBe(en.CvsPage.pendingTitle);
  });
});

describe("CVs section: the list", () => {
  it("shows each CV with its name and its date", async () => {
    serve(list("Alpha", "Beta"));
    renderSection();

    await waitFor(() => expect(rows()).toHaveLength(2));
    expect(rows()[0].textContent).toContain("Alpha");
    expect(rows()[0].textContent).toContain("Updated 30 December 2026");
    expect(rows()[1].textContent).toContain("Beta");
  });

  it("writes the date in the time zone of the browser, not the one of UTC", async () => {
    // 23:30 UTC on 30 December is already 31 December in Madrid (UTC+1 in winter).
    vi.stubEnv("TZ", "Europe/Madrid");
    serve(() =>
      json(200, [{ id: "a", name: "Alpha", version: 1, updated_at: "2026-12-30T23:30:00Z" }]),
    );
    renderSection();

    await waitFor(() => expect(rows()).toHaveLength(1));
    expect(rows()[0].textContent).toContain("Updated 31 December 2026");
  });

  it("writes the same instant as the day before in a zone behind UTC", async () => {
    // The same instant is 15:30 on 30 December in Los Angeles (UTC-8 in winter).
    vi.stubEnv("TZ", "America/Los_Angeles");
    serve(() =>
      json(200, [{ id: "a", name: "Alpha", version: 1, updated_at: "2026-12-30T23:30:00Z" }]),
    );
    renderSection();

    await waitFor(() => expect(rows()).toHaveLength(1));
    expect(rows()[0].textContent).toContain("Updated 30 December 2026");
  });
});

describe("CVs section: states", () => {
  it("shows the empty text with no button", async () => {
    serve(list());
    renderSection();

    await screen.findByText(en.CvsPage.emptyTitle);
    expect(screen.getByText(en.CvsPage.emptyText)).toBeTruthy();
    // The header has the theme button, so only the content is checked.
    expect(within(screen.getByRole("main")).queryByRole("button")).toBeNull();
  });

  it("shows the loading text and no list", () => {
    serve("never");
    renderSection();

    expect(screen.getByText(en.CvsPage.loading)).toBeTruthy();
    expect(rows()).toHaveLength(0);
  });

  it("says the API does not answer when the request fails", async () => {
    serve(new TypeError("Failed to fetch"));
    renderSection();

    await screen.findByText(en.CvsPage.errors.apiDown.title);
    expect(screen.getByText(en.CvsPage.errors.apiDown.text)).toBeTruthy();
    expect(tryAgain()).toBeTruthy();
  });

  it("says the API does not answer after the time limit", async () => {
    serve(new DOMException("The operation timed out.", "TimeoutError"));
    renderSection();

    await screen.findByText(en.CvsPage.errors.apiDown.title);
    expect(tryAgain()).toBeTruthy();
  });

  it("says the database does not answer", async () => {
    serve(() => json(503, { error: { code: "DATABASE_UNAVAILABLE" } }));
    renderSection();

    await screen.findByText(en.CvsPage.errors.databaseDown.title);
    expect(screen.getByText(en.CvsPage.errors.databaseDown.text)).toBeTruthy();
    expect(tryAgain()).toBeTruthy();
  });

  it("shows a generic error and nothing from the response body", async () => {
    const marker = "RAW-BODY-marker-7f3a";
    serve(() => json(500, { error: { code: "BOOM", detail: marker } }));
    renderSection();

    await screen.findByText(en.CvsPage.errors.unknownError.title);
    expect(screen.getByText(en.CvsPage.errors.unknownError.text)).toBeTruthy();
    expect(document.body.textContent).not.toContain(marker);
    expect(document.body.textContent).not.toContain("BOOM");
  });
});

describe("CVs section: try again", () => {
  it("keeps the focus on the button when the retry fails, and the next retry works", async () => {
    const fetchMock = serve(
      new TypeError("Failed to fetch"),
      new TypeError("Failed to fetch"),
      list("Alpha"),
    );
    renderSection();

    await screen.findByText(en.CvsPage.errors.apiDown.title);
    tryAgain().focus();
    fireEvent.click(tryAgain());

    // The second request fails too: the error is shown again.
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    await screen.findByText(en.CvsPage.errors.apiDown.title);
    expect(document.activeElement).toBe(tryAgain());

    fireEvent.click(tryAgain());
    await waitFor(() => expect(heading().textContent).toBe("1 saved CV"));
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(document.activeElement).toBe(heading());
  });
});

describe("CVs section: refresh and offline", () => {
  it("replaces the list with the error when a refresh fails on focus", async () => {
    serve(list("Alpha"), new TypeError("Failed to fetch"));
    renderSection();

    await waitFor(() => expect(rows()).toHaveLength(1));
    window.dispatchEvent(new Event("focus"));
    document.dispatchEvent(new Event("visibilitychange", { bubbles: true }));

    await screen.findByText(en.CvsPage.errors.apiDown.title);
    expect(rows()).toHaveLength(0);
    expect(tryAgain()).toBeTruthy();
  });

  it("still makes the request when the browser says it is offline", async () => {
    onlineManager.setOnline(false);
    const fetchMock = serve(list("Alpha"));
    try {
      renderSection();

      await waitFor(() => expect(rows()).toHaveLength(1));
      expect(fetchMock).toHaveBeenCalled();
    } finally {
      onlineManager.setOnline(true);
    }
  });
});

describe("CVs section: console", () => {
  const levels = ["log", "info", "warn", "error", "debug"] as const;

  it("writes no CV name and no response body to the console", async () => {
    const marker = "RAW-BODY-console-marker-9c1e";
    const spies = levels.map((level) => vi.spyOn(console, level).mockImplementation(() => {}));
    try {
      serve(list("Secret CV Name"));
      renderSection();
      await waitFor(() => expect(rows()).toHaveLength(1));
      cleanup();

      serve(() => json(500, { error: { code: "BOOM", detail: marker } }));
      renderSection();
      await screen.findByText(en.CvsPage.errors.unknownError.title);

      const logged = spies
        .flatMap((spy) => spy.mock.calls)
        .map((args) => args.map(String).join(" "))
        .join("\n");
      expect(logged).not.toContain("Secret CV Name");
      expect(logged).not.toContain(marker);
    } finally {
      for (const spy of spies) spy.mockRestore();
    }
  });
});

describe("CVs section: links", () => {
  it("each row links to its CV and the header to the import page", async () => {
    serve(list("Alpha", "Beta"));
    renderSection();

    await waitFor(() => expect(rows()).toHaveLength(2));
    const links = Array.from(document.querySelectorAll<HTMLAnchorElement>("main li a"));
    expect(links.map((link) => link.getAttribute("href"))).toEqual(["/cvs/id-0", "/cvs/id-1"]);
    const importLink = screen.getByRole("link", { name: en.CvsPage.importCv });
    expect(importLink.getAttribute("href")).toBe("/cvs/import");
  });
});
