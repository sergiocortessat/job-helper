// @vitest-environment jsdom
// When a tap, the list or a new item asks the API for an item, and when it does not.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { profileQuery } from "@/features/profiles/hooks/use-profile";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import { ProfilesSection } from "@/features/profiles/sections/profiles-section";
import { justSavedProfile } from "@/features/profiles/utils/just-saved";
import { resumeQuery } from "@/features/resumes/hooks/use-resume";
import { ResumeSection } from "@/features/resumes/sections/resume-section";
import { justSavedResume } from "@/features/resumes/utils/just-saved";
import { keepCopy } from "@/lib/saved-item";
import en from "../../locales/en.json" with { type: "json" };
import { json, requestsOf, routes, writesOf } from "./helpers/fetch-steps";
import { router } from "./helpers/navigation-mock";
import { profileOf, summaryOf } from "./helpers/profile-fixtures";
import { cleanup, stubBrowser } from "./helpers/render";
import { copyOf, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

const ONE = "GET /search-profiles/profile-1";
const OTHER = "GET /search-profiles/profile-2";
const OTHER_NAME = "Other profile";
const LIST = "GET /search-profiles";
const RESUMES = "GET /resumes";
const READ_CV = "GET /resumes/resume-1";
const other = () => profileOf({ id: "profile-2", name: OTHER_NAME });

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

function mount(ui: ReactNode, client = newClient()) {
  return render(ui, {
    wrapper: ({ children }) => <Providers client={client}>{children}</Providers>,
  });
}

/** Two profiles in the list, and a CV for the form. */
function serve(extra: Record<string, () => Response> = {}) {
  return routes({
    [ONE]: () => json(200, profileOf()),
    [OTHER]: () => json(200, other()),
    [LIST]: () => json(200, [summaryOf(profileOf()), summaryOf(other())]),
    [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
    ...extra,
  });
}

const countOf = (fetchMock: ReturnType<typeof serve>, key: string) =>
  requestsOf(fetchMock).filter(({ method, path }) => `${method} ${path}` === key).length;
const tab = (name: string) => screen.getByRole("link", { name });
const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  router.push.mockClear();
  router.replace.mockClear();
});

describe("the tabs of profiles", () => {
  it("a tap on another profile's tab asks for that profile once, and the page opens", async () => {
    const fetchMock = serve();
    mount(<ProfileSection id="profile-1" />);
    await screen.findByLabelText("Profile name");
    fireEvent.click(tab(OTHER_NAME));

    await waitFor(() => expect(countOf(fetchMock, OTHER)).toBe(1));
    expect(router.push).toHaveBeenCalledWith("/profiles/profile-2");
    await pause(0);
    expect(countOf(fetchMock, OTHER)).toBe(1);
  });

  it("a tap on the current tab asks for nothing", async () => {
    const fetchMock = serve();
    mount(<ProfileSection id="profile-1" />);
    await screen.findByLabelText("Profile name");
    const before = countOf(fetchMock, ONE);
    fireEvent.click(tab(profileOf().name));

    await pause(0);
    expect(countOf(fetchMock, OTHER)).toBe(0);
    expect(countOf(fetchMock, ONE)).toBe(before);
  });

  it("a modified click on another profile's tab asks for nothing", async () => {
    const fetchMock = serve();
    mount(<ProfileSection id="profile-1" />);
    await screen.findByLabelText("Profile name");
    fireEvent.click(tab(OTHER_NAME), { ctrlKey: true });

    await pause(0);
    expect(countOf(fetchMock, OTHER)).toBe(0);
    expect(router.push).not.toHaveBeenCalled();
  });

  it("a tap stopped by the unsaved-changes dialog asks for nothing; Discard changes asks once", async () => {
    const fetchMock = serve({ [ONE]: () => json(200, profileOf()) });
    mount(<ProfileSection id="profile-1" />);
    const name = (await screen.findByLabelText("Profile name")) as HTMLInputElement;
    fireEvent.change(name, { target: { value: "Changed" } });
    fireEvent.click(tab(OTHER_NAME));

    const dialog = await screen.findByRole("alertdialog");
    await pause(0);
    expect(countOf(fetchMock, OTHER)).toBe(0);

    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));
    await waitFor(() => expect(countOf(fetchMock, OTHER)).toBe(1));
    expect(router.push).toHaveBeenCalledWith("/profiles/profile-2");
  });
});

describe("the page /profiles", () => {
  it("asks for the first profile once, and then moves to its page", async () => {
    const fetchMock = serve();
    mount(<ProfilesSection />);

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/profiles/profile-1"));
    await pause(0);
    expect(countOf(fetchMock, ONE)).toBe(1);
  });
});

describe("a just-created item", () => {
  it("a new profile is drawn from its answer: no request and no check text, also after 500 ms", async () => {
    const fetchMock = serve();
    const client = newClient();
    const profile = profileOf();
    justSavedProfile.keep(profile);
    await keepCopy(client, profileQuery("profile-1").queryKey, profile);
    mount(<ProfileSection id="profile-1" />, client);

    await screen.findByLabelText("Profile name");
    await pause(600);
    expect(countOf(fetchMock, ONE)).toBe(0);
    expect(screen.queryByText(en.VersionCheck.checking)).toBeNull();
  });

  it("a new CV is drawn from its answer: no request and no check text, also after 500 ms", async () => {
    const fetchMock = routes({ [READ_CV]: () => json(200, copyOf(SAMPLE_RESUME)) });
    const client = newClient();
    const resume = copyOf(SAMPLE_RESUME);
    justSavedResume.keep(resume);
    await keepCopy(client, resumeQuery("resume-1").queryKey, resume);
    mount(<ResumeSection id="resume-1" />, client);

    await screen.findByLabelText("Name");
    await pause(600);
    expect(countOf(fetchMock, READ_CV)).toBe(0);
    expect(screen.queryByText(en.VersionCheck.checking)).toBeNull();
  });
});

describe("storage", () => {
  it("nothing is written to localStorage or sessionStorage after opening, saving and coming back", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const fetchMock = serve({
      "POST /search-profiles/profile-1/revise": () =>
        json(200, profileOf({ version: 2, name: "Mine" })),
    });
    const client = newClient();
    const first = mount(<ProfileSection id="profile-1" />, client);
    const name = (await screen.findByLabelText("Profile name")) as HTMLInputElement;
    fireEvent.change(name, { target: { value: "Mine" } });
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.save }));
    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    await pause(0);
    first.unmount();

    mount(<ProfileSection id="profile-1" />, client);
    await screen.findByLabelText("Profile name");
    await pause(600);
    expect(setItem).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });
});
