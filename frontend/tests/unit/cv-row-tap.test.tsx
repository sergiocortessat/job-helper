// @vitest-environment jsdom
// A tap on a CV row asks the API for that CV at once, and a click that does not open it asks nothing.
import { onlineManager } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ResumesSection } from "@/features/resumes";
import { QueryProvider } from "@/providers/query-provider";
import en from "../../locales/en.json" with { type: "json" };
import { json, requestsOf, routes } from "./helpers/fetch-steps";
import { router } from "./helpers/navigation-mock";
import { cleanup, stubBrowser } from "./helpers/render";
import { copyOf, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

const READ = "GET /resumes/resume-1";

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  onlineManager.setOnline(true);
  router.push.mockClear();
});

function renderList() {
  return render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryProvider>
        <ResumesSection />
      </QueryProvider>
    </NextIntlClientProvider>,
  );
}

/** The list with one CV, and the CV itself; its request is counted. */
function serveList() {
  return routes({
    "GET /resumes": () =>
      json(200, [
        {
          id: SAMPLE_RESUME.id,
          name: SAMPLE_RESUME.name,
          version: SAMPLE_RESUME.version,
          updated_at: SAMPLE_RESUME.updated_at,
        },
      ]),
    [READ]: () => json(200, copyOf(SAMPLE_RESUME)),
  });
}

const readsOf = (fetchMock: ReturnType<typeof serveList>) =>
  requestsOf(fetchMock).filter(({ method, path }) => `${method} ${path}` === READ).length;

describe("a tap on a CV row", () => {
  it("asks for the CV once, before the page opens it", async () => {
    const fetchMock = serveList();
    renderList();
    fireEvent.click(await screen.findByRole("link", { name: new RegExp(SAMPLE_RESUME.name) }));

    await waitFor(() => expect(readsOf(fetchMock)).toBe(1));
    expect(router.push).toHaveBeenCalledWith(`/cvs/${SAMPLE_RESUME.id}`);
  });

  it("asks nothing for a modified click, which opens another browser tab", async () => {
    const fetchMock = serveList();
    renderList();
    const link = await screen.findByRole("link", { name: new RegExp(SAMPLE_RESUME.name) });
    fireEvent.click(link, { ctrlKey: true });

    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(readsOf(fetchMock)).toBe(0);
    expect(router.push).not.toHaveBeenCalled();
  });
});
