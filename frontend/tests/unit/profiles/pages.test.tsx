// @vitest-environment jsdom
import { onlineManager } from "@tanstack/react-query";
import { screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NewProfileSection } from "@/features/profiles/sections/new-profile-section";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import { ProfilesSection } from "@/features/profiles/sections/profiles-section";
import en from "../../../locales/en.json" with { type: "json" };
import { json, routes, type Step } from "../helpers/fetch-steps";
import { router } from "../helpers/navigation-mock";
import { profileOf, summaryOf } from "../helpers/profile-fixtures";
import { cleanup, renderWithProviders, stubBrowser } from "../helpers/render";
import { apiError, SAMPLE_RESUME } from "../helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("../helpers/navigation-mock"));
vi.mock("next/navigation", () => import("../helpers/navigation-mock"));

const LIST = "GET /search-profiles";
const ONE = "GET /search-profiles/profile-1";
const RESUMES = "GET /resumes";

const PROFILES = [
  summaryOf(profileOf()),
  summaryOf(profileOf({ id: "profile-2", name: "Second profile" })),
];
const CV_LIST = [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }];

const heading = () => screen.getByRole("heading", { level: 1 });
const link = (name: string) => screen.queryAllByRole("link", { name });

beforeEach(() => {
  stubBrowser(true);
  router.replace.mockClear();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  onlineManager.setOnline(true);
});

describe("the page /profiles", () => {
  it("opens the first profile of the list", async () => {
    routes({ [LIST]: () => json(200, PROFILES), [RESUMES]: () => json(200, CV_LIST) });
    renderWithProviders(<ProfilesSection />);
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/profiles/profile-1"));
  });

  it("says there is no CV and links to the import when there is none", async () => {
    routes({ [LIST]: () => json(200, []), [RESUMES]: () => json(200, []) });
    renderWithProviders(<ProfilesSection />);
    expect(await screen.findByText(en.ProfilesPage.emptyTitle)).toBeTruthy();
    expect(link("Import CV")[0].getAttribute("href")).toBe("/cvs/import");
    expect(link("New profile")).toHaveLength(0);
  });

  it("offers a new profile when there is a CV but no profile", async () => {
    routes({ [LIST]: () => json(200, []), [RESUMES]: () => json(200, CV_LIST) });
    renderWithProviders(<ProfilesSection />);
    await screen.findByText(en.ProfilesPage.noProfile.heading);
    expect(link("New profile")[0].getAttribute("href")).toBe("/profiles/new");
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("shows the loading text while the list has not arrived", () => {
    routes({ [LIST]: "never", [RESUMES]: "never" });
    renderWithProviders(<ProfilesSection />);
    expect(heading().textContent).toBe(en.ProfilesPage.pendingTitle);
    expect(screen.getByText(en.ProfilesPage.loadingList)).toBeTruthy();
  });

  it.each([
    [
      "the API does not answer",
      new TypeError("Failed to fetch"),
      en.ProfilesPage.errors.apiDown.title,
    ],
    [
      "the database does not answer",
      () => json(500, apiError("DATABASE_UNAVAILABLE")),
      en.ProfilesPage.errors.databaseDown.title,
    ],
    [
      "something else fails",
      () => json(500, apiError("UNKNOWN")),
      en.ProfilesPage.errors.unknownError.title,
    ],
  ])("says so with a way to try again when %s", async (_case, failure, text) => {
    routes({ [LIST]: failure as Step, [RESUMES]: () => json(200, CV_LIST) });
    renderWithProviders(<ProfilesSection />);
    expect(await screen.findByText(text)).toBeTruthy();
    expect(screen.getByRole("button", { name: en.ProfilesPage.tryAgain })).toBeTruthy();
  });
});

describe("the page of a new profile", () => {
  it("has no tabs of its own: the new profile is the current tab", async () => {
    routes({ [LIST]: () => json(200, PROFILES), [RESUMES]: () => json(200, CV_LIST) });
    renderWithProviders(<NewProfileSection />);
    await screen.findByLabelText("Profile name");
    const current = screen.getByRole("link", { name: "New profile" });
    expect(current.getAttribute("aria-current")).toBe("page");
  });

  it("hides the New profile button, since the page is that profile", async () => {
    routes({ [LIST]: () => json(200, PROFILES), [RESUMES]: () => json(200, CV_LIST) });
    renderWithProviders(<NewProfileSection />);
    await screen.findByLabelText("Profile name");
    expect(link("New profile")).toHaveLength(1);
  });

  it("says a CV is needed when there is none", async () => {
    routes({ [LIST]: () => json(200, []), [RESUMES]: () => json(200, []) });
    renderWithProviders(<NewProfileSection />);
    expect(await screen.findByText(en.ProfilesPage.noCv.heading)).toBeTruthy();
    expect(link("Import CV")).toHaveLength(1);
  });
});

describe("the page of a saved profile", () => {
  it("shows the first profile's form with the current tab marked", async () => {
    routes({
      [ONE]: () => json(200, profileOf()),
      [LIST]: () => json(200, PROFILES),
      [RESUMES]: () => json(200, CV_LIST),
    });
    renderWithProviders(<ProfileSection id="profile-1" />);
    await screen.findByLabelText("Profile name");
    expect(link("Sample profile")[0].getAttribute("aria-current")).toBe("page");
    expect(link("Second profile")[0].getAttribute("aria-current")).toBeNull();
    expect(link("Second profile")[0].getAttribute("href")).toBe("/profiles/profile-2");
  });

  it("shows the loading text while the profile has not arrived", () => {
    routes({
      [ONE]: "never",
      [LIST]: () => json(200, PROFILES),
      [RESUMES]: () => json(200, CV_LIST),
    });
    renderWithProviders(<ProfileSection id="profile-1" />);
    expect(screen.getByText(en.ProfilesPage.loadingProfile)).toBeTruthy();
  });

  it("says the profile does not exist, with a link back to the list", async () => {
    routes({
      [ONE]: () => json(404, apiError("SEARCH_PROFILE_NOT_FOUND")),
      [LIST]: () => json(200, PROFILES),
      [RESUMES]: () => json(200, CV_LIST),
    });
    renderWithProviders(<ProfileSection id="profile-1" />);
    expect(await screen.findByText(en.ProfilesPage.notFoundTitle)).toBeTruthy();
    expect(link(en.ProfilesPage.goToProfiles)[0].getAttribute("href")).toBe("/profiles");
  });

  it("says the profile does not exist for an address that is not an id", async () => {
    routes({
      "GET /search-profiles/not-an-id": () => json(404, apiError("SEARCH_PROFILE_NOT_FOUND")),
      [LIST]: () => json(200, PROFILES),
      [RESUMES]: () => json(200, CV_LIST),
    });
    renderWithProviders(<ProfileSection id="not-an-id" />);
    expect(await screen.findByText(en.ProfilesPage.notFoundTitle)).toBeTruthy();
  });

  it("keeps the form when only the list of profiles fails", async () => {
    routes({
      [ONE]: () => json(200, profileOf()),
      [LIST]: () => json(500, apiError("UNKNOWN")),
      [RESUMES]: () => json(200, CV_LIST),
    });
    renderWithProviders(<ProfileSection id="profile-1" />);
    await screen.findByLabelText("Profile name");
    expect(screen.getByText(en.ProfilesPage.listFailed)).toBeTruthy();
    expect(link("New profile")).toHaveLength(1);
  });

  it("shows the profile's own error with a way to try again", async () => {
    routes({
      [ONE]: () => json(500, apiError("DATABASE_UNAVAILABLE")),
      [LIST]: () => json(200, PROFILES),
      [RESUMES]: () => json(200, CV_LIST),
    });
    renderWithProviders(<ProfileSection id="profile-1" />);
    expect(await screen.findByText(en.ProfilesPage.errors.databaseDown.title)).toBeTruthy();
    expect(screen.getByRole("button", { name: en.ProfilesPage.tryAgain })).toBeTruthy();
  });
});

describe("the list of tabs", () => {
  it("has one tab per profile, in the order of the API", async () => {
    routes({
      [ONE]: () => json(200, profileOf()),
      [LIST]: () => json(200, PROFILES),
      [RESUMES]: () => json(200, CV_LIST),
    });
    renderWithProviders(<ProfileSection id="profile-1" />);
    await screen.findByLabelText("Profile name");
    const names = screen
      .getByRole("navigation", { name: en.ProfilesPage.tabsLabel })
      .querySelectorAll("a");
    expect([...names].map((a) => a.textContent)).toEqual(["Sample profile", "Second profile"]);
  });
});
