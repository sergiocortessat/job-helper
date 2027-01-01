// @vitest-environment jsdom
// Focus after a newer version or a gone item, a tap whose request failed, and a first open.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import en from "../../locales/en.json" with { type: "json" };
import { deferred, json, requestsOf, routes } from "./helpers/fetch-steps";
import { profileOf, summaryOf } from "./helpers/profile-fixtures";
import { cleanup, stubBrowser } from "./helpers/render";
import { apiError, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

const ONE = "GET /search-profiles/profile-1";
const OTHER = "GET /search-profiles/profile-2";
const LIST = "GET /search-profiles";
const RESUMES = "GET /resumes";
const OTHER_NAME = "Other profile";
const NEWER_TITLE = "Other role";
const NEWER_NAME = "Saved elsewhere";
const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function Providers({ client, children }: { client: QueryClient; children: ReactNode }) {
  return (
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </NextIntlClientProvider>
  );
}

function newClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
}

function mount(ui: ReactNode, client: QueryClient) {
  return render(ui, {
    wrapper: ({ children }) => <Providers client={client}>{children}</Providers>,
  });
}

const lists = () => ({
  [LIST]: () =>
    json(200, [
      summaryOf(profileOf()),
      summaryOf(profileOf({ id: "profile-2", name: OTHER_NAME })),
    ]),
  [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
});

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("a newer version with the focus in a list", () => {
  it("keeps the focus on the same job title field and shows the newer version in the title", async () => {
    const check = deferred();
    routes({ [ONE]: [() => json(200, profileOf()), check.response], ...lists() });
    const client = newClient();
    const first = mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");
    first.unmount();
    mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");

    const title = screen.getAllByRole("textbox", { name: /^Job title/ })[0] as HTMLInputElement;
    title.focus();
    check.answer(
      json(
        200,
        profileOf({
          version: 2,
          name: NEWER_NAME,
          job_titles: [{ title: NEWER_TITLE, synonyms: [] }],
        }),
      ),
    );

    // The form redraws its list, so the field is read again after the newer version is in.
    await waitFor(() =>
      expect(screen.getAllByRole("textbox", { name: /^Job title/ })[0]).toHaveProperty(
        "value",
        NEWER_TITLE,
      ),
    );
    const after = screen.getAllByRole("textbox", { name: /^Job title/ })[0];
    expect(document.activeElement).toBe(after);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toContain(NEWER_TITLE);
  });
});

describe("a tap whose request failed", () => {
  it("is not asked again when its page opens, shows the error, and Try again asks once", async () => {
    const fetchMock = routes({
      [ONE]: () => json(200, profileOf()),
      [OTHER]: [
        new TypeError("Failed to fetch"),
        () => json(200, profileOf({ id: "profile-2", name: OTHER_NAME })),
      ],
      ...lists(),
    });
    const client = newClient();
    const first = mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");
    fireEvent.click(screen.getByRole("link", { name: OTHER_NAME }));
    await pause(20);
    // The tap asked once, and the request failed.
    expect(
      requestsOf(fetchMock).filter(({ path }) => path === "/search-profiles/profile-2"),
    ).toHaveLength(1);
    first.unmount();

    mount(<ProfileSection id="profile-2" />, client);
    expect(await screen.findByText(en.ProfilesPage.errors.apiDown.title)).toBeTruthy();
    await pause(20);
    expect(
      requestsOf(fetchMock).filter(({ path }) => path === "/search-profiles/profile-2"),
    ).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: en.ProfilesPage.tryAgain }));
    await screen.findByLabelText("Profile name");
    expect(
      requestsOf(fetchMock).filter(({ path }) => path === "/search-profiles/profile-2"),
    ).toHaveLength(2);
  });
});

describe("a gone item with a clean form", () => {
  it("moves the focus from the form to the title", async () => {
    const check = deferred();
    routes({
      [ONE]: [
        () => json(200, profileOf()),
        check.response,
        () => json(404, apiError("SEARCH_PROFILE_NOT_FOUND")),
      ],
      ...lists(),
    });
    const client = newClient();
    const first = mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");
    first.unmount();
    mount(<ProfileSection id="profile-1" />, client);
    const name = (await screen.findByLabelText("Profile name")) as HTMLInputElement;
    name.focus();

    check.answer(json(404, apiError("SEARCH_PROFILE_NOT_FOUND")));
    await waitFor(() => expect(screen.queryByLabelText("Profile name")).toBeNull());
    expect(document.activeElement).toBe(screen.getByRole("heading", { level: 1 }));
  });
});

describe("a first open", () => {
  it("shows no check text while a first answer is slower than 500 ms, and draws the form when it comes", async () => {
    const first = deferred();
    routes({ [ONE]: first.response, ...lists() });
    mount(<ProfileSection id="profile-1" />, newClient());

    await pause(700);
    expect(screen.queryByText(en.VersionCheck.checking)).toBeNull();
    expect(screen.queryByLabelText("Profile name")).toBeNull();

    first.answer(json(200, profileOf()));
    expect(await screen.findByLabelText("Profile name")).toBeTruthy();
    expect(screen.queryByText(en.VersionCheck.checking)).toBeNull();
  });
});
