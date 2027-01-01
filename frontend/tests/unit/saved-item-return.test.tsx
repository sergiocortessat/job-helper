// @vitest-environment jsdom
// What a visit finds after a save, a create or a gone item, and how long a copy stays in memory.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { profileQuery } from "@/features/profiles/hooks/use-profile";
import { NewProfileSection } from "@/features/profiles/sections/new-profile-section";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import { ResumeSection } from "@/features/resumes/sections/resume-section";
import { QueryProvider } from "@/providers/query-provider";
import en from "../../locales/en.json" with { type: "json" };
import { deferred, json, requestsOf, routes, writesOf } from "./helpers/fetch-steps";
import { profileOf, summaryOf } from "./helpers/profile-fixtures";
import { cleanup, stubBrowser } from "./helpers/render";
import { apiError, copyOf, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

const ONE = "GET /search-profiles/profile-1";
const REVISE = "POST /search-profiles/profile-1/revise";
const CREATE = "POST /search-profiles";
const NEW = "GET /search-profiles/profile-9";
const LIST = "GET /search-profiles";
const RESUMES = "GET /resumes";
const READ_CV = "GET /resumes/resume-1";
const REVISE_CV = "POST /resumes/resume-1/revise";
const SAVED = "Saved while away";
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

const field = (label: string) => screen.getByLabelText(label) as HTMLInputElement;
const countOf = (fetchMock: ReturnType<typeof routes>, key: string) =>
  requestsOf(fetchMock).filter(({ method, path }) => `${method} ${path}` === key).length;

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("a save that answers while the page is closed", () => {
  it("a profile: the next visit starts from the saved version, not the old copy", async () => {
    const save = deferred();
    routes({
      [ONE]: [() => json(200, profileOf()), "never"],
      [REVISE]: save.response,
      [LIST]: () => json(200, [summaryOf(profileOf())]),
      [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
    });
    const client = newClient();
    const first = mount(<ProfileSection id="profile-1" />, client);
    fireEvent.change(await screen.findByLabelText("Profile name"), { target: { value: "Mine" } });
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.save }));
    await waitFor(() => expect(screen.queryByLabelText("Profile name")).not.toBeNull());
    first.unmount();

    save.answer(json(200, profileOf({ version: 2, name: SAVED })));
    await pause(20);
    mount(<ProfileSection id="profile-1" />, client);
    expect(field("Profile name").value).toBe(SAVED);
  });

  it("a CV: the next visit starts from the saved version, not the old copy", async () => {
    const save = deferred();
    routes({
      [READ_CV]: [() => json(200, copyOf(SAMPLE_RESUME)), "never"],
      [REVISE_CV]: save.response,
    });
    const client = newClient();
    const first = mount(<ResumeSection id="resume-1" />, client);
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Mine" } });
    fireEvent.click(screen.getByRole("button", { name: en.ResumeForm.bar.save }));
    await waitFor(() => expect(screen.queryByLabelText("Name")).not.toBeNull());
    first.unmount();

    save.answer(json(200, { ...copyOf(SAMPLE_RESUME), version: 2, name: SAVED }));
    await pause(20);
    mount(<ResumeSection id="resume-1" />, client);
    expect(field("Name").value).toBe(SAVED);
  });

  it("an older check answer that arrives after the save does not replace the saved version", async () => {
    const check = deferred();
    const fetchMock = routes({
      [ONE]: [() => json(200, profileOf()), check.response, "never"],
      [REVISE]: () => json(200, profileOf({ version: 2, name: SAVED })),
      [LIST]: () => json(200, [summaryOf(profileOf())]),
      [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
    });
    const client = newClient();
    const first = mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");
    first.unmount();
    mount(<ProfileSection id="profile-1" />, client);
    fireEvent.change(await screen.findByLabelText("Profile name"), { target: { value: "Mine" } });
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.save }));
    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    await pause(20);

    check.answer(json(200, profileOf({ version: 1, name: "Older answer" })));
    await pause(20);
    cleanup();
    mount(<ProfileSection id="profile-1" />, client);
    expect(field("Profile name").value).toBe(SAVED);
  });

  /** Fills the real new-profile form with one CV, one country and one job title, and saves it. */
  async function saveNewProfile(create: ReturnType<typeof deferred>, client: QueryClient) {
    const fetchMock = routes({
      [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
      [LIST]: () => json(200, []),
      [CREATE]: create.response,
      [NEW]: () => json(200, profileOf({ id: "profile-9", name: "Created name" })),
    });
    const user = userEvent.setup();
    const page = mount(<NewProfileSection />, client);
    fireEvent.change(await screen.findByLabelText("Profile name"), {
      target: { value: "Created name" },
    });
    await user.click(screen.getByRole("combobox", { name: "CV to compare with" }));
    await user.click(await screen.findByRole("option", { name: SAMPLE_RESUME.name }));
    await user.click(screen.getByRole("combobox", { name: "You work from" }));
    await user.type(await screen.findByRole("searchbox", { name: "You work from" }), "Spain");
    await user.click(await screen.findByRole("option", { name: "Spain" }));
    fireEvent.change(
      screen.getAllByRole("textbox", { name: /^Job title/ })[0] as HTMLInputElement,
      {
        target: { value: "Data engineer" },
      },
    );
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.save }));
    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    return { fetchMock, page };
  }

  it("a profile created in the real form, left before its answer: the next visit draws the saved copy", async () => {
    const create = deferred();
    const client = newClient();
    const { page } = await saveNewProfile(create, client);
    page.unmount();
    create.answer(json(201, profileOf({ id: "profile-9", name: "Created name" })));
    await pause(20);

    mount(<ProfileSection id="profile-9" />, client);
    expect(field("Profile name").value).toBe("Created name");
  });

  it("a profile created in the real form and answered on its page: its next open asks for nothing and shows no check", async () => {
    const create = deferred();
    const client = newClient();
    const { fetchMock, page } = await saveNewProfile(create, client);
    create.answer(json(201, profileOf({ id: "profile-9", name: "Created name" })));
    await pause(20);
    page.unmount();

    mount(<ProfileSection id="profile-9" />, client);
    await pause(600);
    expect(countOf(fetchMock, NEW)).toBe(0);
    expect(screen.queryByText(en.VersionCheck.checking)).toBeNull();
  });
});

describe("a copy that stays in memory", () => {
  it("draws a profile's copy more than five minutes after its page was closed, with the real provider", async () => {
    vi.useFakeTimers();
    routes({
      [ONE]: [() => json(200, profileOf()), "never"],
      [LIST]: () => json(200, [summaryOf(profileOf())]),
      [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
    });
    const tree = (show: boolean) => (
      <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
        <QueryProvider>{show ? <ProfileSection id="profile-1" /> : null}</QueryProvider>
      </NextIntlClientProvider>
    );
    const view = render(tree(true));
    await vi.advanceTimersByTimeAsync(50);
    expect(field("Profile name").value).toBe("Sample profile");

    view.rerender(tree(false));
    await vi.advanceTimersByTimeAsync(6 * 60 * 1000);
    view.rerender(tree(true));
    expect(field("Profile name").value).toBe("Sample profile");
  });
});

describe("a gone item on a later visit", () => {
  it("its copy is dropped from memory, and a later visit does not draw it", async () => {
    const check = deferred();
    routes({
      [ONE]: [
        () => json(200, profileOf()),
        check.response,
        () => json(404, apiError("SEARCH_PROFILE_NOT_FOUND")),
      ],
      [LIST]: () => json(200, [summaryOf(profileOf())]),
      [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
    });
    const client = newClient();
    const first = mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");
    first.unmount();
    mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");
    check.answer(json(404, apiError("SEARCH_PROFILE_NOT_FOUND")));
    await waitFor(() => expect(screen.queryByLabelText("Profile name")).toBeNull());
    cleanup();

    // The copy is not in memory any more, so the next visit has nothing to draw.
    expect(
      client.getQueryCache().find({ queryKey: profileQuery("profile-1").queryKey, exact: true }),
    ).toBeUndefined();
    mount(<ProfileSection id="profile-1" />, client);
    expect(screen.queryByLabelText("Profile name")).toBeNull();
  });
});
