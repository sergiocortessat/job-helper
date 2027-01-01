// @vitest-environment jsdom
// The check for changes of a saved profile and of a saved CV, seen from their forms. A second visit
// in the same client asks the API again, so the answer of that check is the one the test controls.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, type Mock, vi } from "vitest";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import { ResumeSection } from "@/features/resumes/sections/resume-section";
import en from "../../locales/en.json" with { type: "json" };
import { deferred, json, requestsOf, routes, type Step, writesOf } from "./helpers/fetch-steps";
import { profileOf, summaryOf } from "./helpers/profile-fixtures";
import { cleanup, stubBrowser } from "./helpers/render";
import { apiError, copyOf, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

type Config = {
  name: string;
  ui: () => ReactNode;
  read: string;
  revise: string;
  extra: Record<string, Step | Step[]>;
  field: string;
  save: string;
  changed: { heading: string; load: string; loadFailed: string };
  gone: { heading: string };
  notFoundCode: string;
  sample: () => { id: string; name: string; version: number };
  saved: (version: number, name: string) => unknown;
};

const PROFILE: Config = {
  name: "profile",
  ui: () => <ProfileSection id="profile-1" />,
  read: "GET /search-profiles/profile-1",
  revise: "POST /search-profiles/profile-1/revise",
  extra: {
    "GET /search-profiles": () => json(200, [summaryOf(profileOf())]),
    "GET /resumes": () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
  },
  field: "Profile name",
  save: en.ProfileForm.bar.save,
  changed: en.ProfileNotice.changed,
  gone: en.ProfileNotice.gone,
  notFoundCode: "SEARCH_PROFILE_NOT_FOUND",
  sample: () => profileOf(),
  saved: (version, name) => profileOf({ version, name }),
};

const CV: Config = {
  name: "CV",
  ui: () => <ResumeSection id="resume-1" />,
  read: "GET /resumes/resume-1",
  revise: "POST /resumes/resume-1/revise",
  extra: {},
  field: "Name",
  save: en.ResumeForm.bar.save,
  changed: en.SaveNotice.changed,
  gone: en.SaveNotice.gone,
  notFoundCode: "RESUME_NOT_FOUND",
  sample: () => copyOf(SAMPLE_RESUME),
  saved: (version, name) => ({ ...copyOf(SAMPLE_RESUME), version, name }),
};

const SAVED_ELSEWHERE = "Saved elsewhere";
const MINE = "Mine";

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** The messages and the client of the app. The same client in two mounts keeps the copy. */
function Providers({ client, children }: { client: QueryClient; children: ReactNode }) {
  return (
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </NextIntlClientProvider>
  );
}

/** Mounts the section. */
function mount(cfg: Config, client: QueryClient) {
  return render(<Providers client={client}>{cfg.ui()}</Providers>);
}

function newClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
}

/** Opens the form, then opens it again: the second open checks the item with the API. */
async function reopen(cfg: Config, client: QueryClient) {
  const first = mount(cfg, client);
  await screen.findByLabelText(cfg.field);
  first.unmount();
  mount(cfg, client);
  return screen.findByLabelText(cfg.field) as Promise<HTMLInputElement>;
}

const field = (cfg: Config) => screen.getByLabelText(cfg.field) as HTMLInputElement;
const text = (value: string) => screen.queryAllByText(value);
/** The requests of the item itself, which the check and a second open ask for. */
const readsOf = (fetchMock: Mock, path: string) =>
  requestsOf(fetchMock).filter((request) => `${request.method} ${request.path}` === path).length;
const flush = () => act(() => new Promise((resolve) => setTimeout(resolve, 0)));

/** The bodies of the POST requests to `path`, as they were sent. */
async function sentBodies(fetchMock: Mock, path: string) {
  const bodies: unknown[] = [];
  for (const [input, init] of fetchMock.mock.calls as [RequestInfo | URL, RequestInit?][]) {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    const method = init?.method ?? (input instanceof Request ? input.method : "GET");
    if (method === "POST" && new URL(url).pathname === path) {
      const raw = init?.body ?? (input instanceof Request ? await input.clone().text() : "");
      bodies.push(JSON.parse(String(raw)));
    }
  }
  return bodies;
}

describe.each([PROFILE, CV])("the check for changes of a saved $name", (cfg) => {
  it("a same version takes nothing from the form", async () => {
    const check = deferred();
    const fetchMock = routes({
      [cfg.read]: [() => json(200, cfg.sample()), check.response],
      ...cfg.extra,
    });
    const client = newClient();
    const input = await reopen(cfg, client);
    check.answer(json(200, cfg.sample()));

    await waitFor(() => expect(readsOf(fetchMock, cfg.read)).toBe(2));
    await flush();
    expect(input.value).toBe(cfg.sample().name);
    expect(text(en.VersionCheck.updated)).toHaveLength(0);
    expect(text(cfg.changed.heading)).toHaveLength(0);
  });

  it("a newer version with a clean form replaces the values and keeps the focus", async () => {
    const check = deferred();
    routes({
      [cfg.read]: [() => json(200, cfg.sample()), check.response],
      ...cfg.extra,
    });
    const client = newClient();
    await reopen(cfg, client);
    field(cfg).focus();
    check.answer(json(200, cfg.saved(2, SAVED_ELSEWHERE)));

    await waitFor(() => expect(field(cfg).value).toBe(SAVED_ELSEWHERE));
    expect(document.activeElement).toBe(field(cfg));
    expect(text(en.VersionCheck.updated)).toHaveLength(1);
    expect(text(cfg.changed.heading)).toHaveLength(0);
  });

  it("a newer version with typed text keeps what was typed and asks before any save", async () => {
    const check = deferred();
    routes({
      [cfg.read]: [() => json(200, cfg.sample()), check.response],
      ...cfg.extra,
    });
    const client = newClient();
    await reopen(cfg, client);
    field(cfg).focus();
    fireEvent.change(field(cfg), { target: { value: MINE } });
    check.answer(json(200, cfg.saved(2, SAVED_ELSEWHERE)));

    await screen.findByRole("region", { name: cfg.changed.heading });
    expect(field(cfg).value).toBe(MINE);
    expect(document.activeElement).toBe(field(cfg));
    expect(screen.getByRole("button", { name: cfg.changed.load })).toBeTruthy();
  });

  it("an item gone from the API with a clean form leaves the page without its form", async () => {
    const check = deferred();
    routes({
      [cfg.read]: [() => json(200, cfg.sample()), check.response],
      ...cfg.extra,
    });
    const client = newClient();
    await reopen(cfg, client);
    check.answer(json(404, apiError(cfg.notFoundCode)));

    await waitFor(() => expect(screen.queryByLabelText(cfg.field)).toBeNull());
    expect(text(cfg.gone.heading)).toHaveLength(0);
  });

  it("an item gone from the API with changes keeps the form and the focus", async () => {
    const check = deferred();
    routes({
      [cfg.read]: [() => json(200, cfg.sample()), check.response],
      ...cfg.extra,
    });
    const client = newClient();
    await reopen(cfg, client);
    field(cfg).focus();
    fireEvent.change(field(cfg), { target: { value: MINE } });
    check.answer(json(404, apiError(cfg.notFoundCode)));

    await screen.findByRole("region", { name: cfg.gone.heading });
    expect(field(cfg).value).toBe(MINE);
    expect(document.activeElement).toBe(field(cfg));
  });

  it("a check without an answer says so, keeps the form usable, and Try again can fail again", async () => {
    const fetchMock = routes({
      [cfg.read]: [
        () => json(200, cfg.sample()),
        new TypeError("Failed to fetch"),
        new TypeError("Failed to fetch"),
        () => json(200, cfg.sample()),
      ],
      ...cfg.extra,
    });
    const client = newClient();
    const input = await reopen(cfg, client);
    await screen.findByText(en.VersionCheck.failed);

    fireEvent.change(input, { target: { value: MINE } });
    expect(input.value).toBe(MINE);
    fireEvent.click(screen.getByRole("button", { name: en.VersionCheck.tryAgain }));
    await waitFor(() => expect(readsOf(fetchMock, cfg.read)).toBe(3));
    await flush();
    expect(text(en.VersionCheck.failed)).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: en.VersionCheck.tryAgain }));
    await waitFor(() => expect(text(en.VersionCheck.failed)).toHaveLength(0));
    expect(input.value).toBe(MINE);
  });

  it("when Try again works, the focus goes to the title", async () => {
    routes({
      [cfg.read]: [
        () => json(200, cfg.sample()),
        new TypeError("Failed to fetch"),
        () => json(200, cfg.sample()),
      ],
      ...cfg.extra,
    });
    const client = newClient();
    await reopen(cfg, client);
    const retry = await screen.findByRole("button", { name: en.VersionCheck.tryAgain });
    retry.focus();
    fireEvent.click(retry);

    await waitFor(() =>
      expect(screen.queryByRole("button", { name: en.VersionCheck.tryAgain })).toBeNull(),
    );
    expect(document.activeElement).toBe(screen.getByRole("heading", { level: 1 }));
  });

  it("a failed load of the saved version leaves one notice, not two", async () => {
    const check = deferred();
    routes({
      [cfg.read]: [() => json(200, cfg.sample()), check.response, new TypeError("Failed to fetch")],
      [cfg.revise]: () => json(409, apiError("CHANGED")),
      ...cfg.extra,
    });
    const client = newClient();
    await reopen(cfg, client);
    fireEvent.change(field(cfg), { target: { value: MINE } });
    check.answer(json(200, cfg.saved(2, SAVED_ELSEWHERE)));
    await screen.findByRole("region", { name: cfg.changed.heading });

    fireEvent.click(screen.getByRole("button", { name: cfg.changed.load }));
    await screen.findByText(cfg.changed.loadFailed);
    expect(screen.getAllByRole("region", { name: cfg.changed.heading })).toHaveLength(1);
    expect(text(cfg.changed.loadFailed)).toHaveLength(1);
    expect(field(cfg).value).toBe(MINE);
  });

  it("a check that ends during a save does nothing until the save ends, and the save sends the version of the form", async () => {
    const check = deferred();
    const save = deferred();
    const fetchMock = routes({
      [cfg.read]: [() => json(200, cfg.sample()), check.response],
      [cfg.revise]: save.response,
      ...cfg.extra,
    });
    const client = newClient();
    await reopen(cfg, client);
    fireEvent.change(field(cfg), { target: { value: MINE } });
    fireEvent.click(screen.getByRole("button", { name: cfg.save }));
    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));

    check.answer(json(200, cfg.saved(2, SAVED_ELSEWHERE)));
    await flush();
    expect(field(cfg).value).toBe(MINE);
    expect(text(cfg.changed.heading)).toHaveLength(0);

    save.answer(json(409, apiError("CHANGED")));
    await screen.findByRole("region", { name: cfg.changed.heading });
    const bodies = (await sentBodies(fetchMock, cfg.revise.split(" ")[1])) as { version: number }[];
    expect(bodies.map(({ version }) => version)).toEqual([1]);
  });

  it("a normal save never shows the changed notice, not even for one render, and writes nothing to storage", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    routes({
      [cfg.read]: [() => json(200, cfg.sample())],
      [cfg.revise]: () => json(200, cfg.saved(2, MINE)),
      ...cfg.extra,
    });
    const seen: boolean[] = [];
    const observer = new MutationObserver(() => {
      seen.push(document.body.textContent?.includes(cfg.changed.heading) ?? false);
    });
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
    const client = newClient();
    const fetchMock = vi.mocked(globalThis.fetch);
    await reopen(cfg, client);
    fireEvent.change(field(cfg), { target: { value: MINE } });
    fireEvent.click(screen.getByRole("button", { name: cfg.save }));

    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    await flush();
    await flush();
    observer.disconnect();

    expect(seen.some(Boolean)).toBe(false);
    expect(setItem).not.toHaveBeenCalled();
  });
});
