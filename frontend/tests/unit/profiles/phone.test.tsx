// @vitest-environment jsdom
import { onlineManager } from "@tanstack/react-query";
import { screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MainMenu } from "@/components/layout/main-menu";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import { json, routes } from "../helpers/fetch-steps";
import { router } from "../helpers/navigation-mock";
import { profileOf, summaryOf } from "../helpers/profile-fixtures";
import { cleanup, renderWithProviders, stubBrowser } from "../helpers/render";
import { SAMPLE_RESUME } from "../helpers/resume-fixtures";

// The pathname is a variable, so a test can say which page is open.
const nav = vi.hoisted(() => ({ pathname: "/cvs" }));

vi.mock("@/lib/i18n/navigation", async () => ({
  ...(await import("../helpers/navigation-mock")),
  usePathname: () => nav.pathname,
}));
vi.mock("next/navigation", () => import("../helpers/navigation-mock"));

const LIST = "GET /search-profiles";
const ONE = "GET /search-profiles/profile-1";
const RESUMES = "GET /resumes";
const CVS = [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }];

/** The five parts of the form, as the phone draws them, in order. */
const PART_NAMES = ["Basics", "Job titles", "Where", "Skip offers with", "What you want"];

/** The folding trigger of a part: its heading, with the summary under the name. */
function triggerOf(partName: string): HTMLElement {
  const heading = screen.getByRole("heading", { level: 2, name: new RegExp(`^${partName}`) });
  return within(heading).getByRole("button");
}

beforeEach(() => {
  stubBrowser(false);
  nav.pathname = "/cvs";
  router.replace.mockClear();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  onlineManager.setOnline(true);
});

/** Opens the saved profile on the phone, and waits until its form is on screen. */
async function openPhoneForm(profile = profileOf()) {
  routes({
    [ONE]: () => json(200, profile),
    [LIST]: () => json(200, [summaryOf(profileOf())]),
    [RESUMES]: () => json(200, CVS),
  });
  renderWithProviders(<ProfileSection id="profile-1" />);
  await screen.findByLabelText("Profile name");
}

describe("the form on the phone", () => {
  it("shows the five parts in this order", async () => {
    await openPhoneForm();
    const shown = screen
      .getAllByRole("heading", { level: 2 })
      .map((heading) => heading.textContent ?? "")
      .filter((text) => PART_NAMES.some((name) => text.startsWith(name)))
      .map((text) => PART_NAMES.find((name) => text.startsWith(name)));

    expect(shown).toEqual(PART_NAMES);
  });

  it("starts with every part folded", async () => {
    await openPhoneForm();
    for (const name of PART_NAMES) {
      expect(triggerOf(name).getAttribute("aria-expanded")).toBe("false");
    }
  });

  it("gives each part its summary and count", async () => {
    await openPhoneForm();
    const summaries: Record<string, string> = {
      Basics: `${SAMPLE_RESUME.name}, from Spain`,
      "Job titles": "Data analyst",
      Where: "Europe, Netherlands, remote or hybrid",
      // Three values in the part, four in More filters, and the age in days as one: eight.
      "Skip offers with": "8 filters",
      "What you want": "Written",
    };

    for (const [name, summary] of Object.entries(summaries)) {
      expect(triggerOf(name).textContent).toBe(`${name}${summary}`);
    }
  });

  it("shows only the CV in the Basics summary when there is no country", async () => {
    await openPhoneForm(profileOf({ work_country: null }));

    expect(triggerOf("Basics").textContent).toBe(`Basics${SAMPLE_RESUME.name}`);
  });

  it("shows nothing in the Basics summary with neither a CV nor a country", async () => {
    await openPhoneForm(profileOf({ work_country: null, resume_id: "resume-missing" }));

    expect(triggerOf("Basics").textContent).toBe("Basics");
  });

  it("says no filters when the skip part is empty", async () => {
    await openPhoneForm(
      profileOf({
        filters: {
          ...profileOf().filters,
          excluded_title_words: [],
          excluded_technologies: [],
          excluded_companies: [],
          excluded_description_words: [],
          excluded_seniority: [],
          excluded_sectors: [],
          excluded_contract_types: [],
          max_offer_age_days: null,
        },
      }),
    );

    expect(triggerOf("Skip offers with").textContent).toBe("Skip offers withNo filters");
  });
});

describe("the main menu on the phone", () => {
  it("lists Jobs, then Profiles, then CVs", () => {
    renderWithProviders(<MainMenu />);
    const names = screen.getAllByRole("link").map((link) => link.textContent);
    expect(names).toEqual(["Jobs", "Profiles", "CVs"]);
  });

  it("marks the CVs page with a filled shape and a heavier text", () => {
    renderWithProviders(<MainMenu />);
    const cvs = screen.getByRole("link", { name: "CVs" });
    const profiles = screen.getByRole("link", { name: "Profiles" });

    expect(cvs.getAttribute("aria-current")).toBe("page");
    expect(profiles.getAttribute("aria-current")).toBeNull();
    // The filled shape is the icon's circle, filled when its link is the current one.
    const shape = cvs.querySelector("span") as HTMLElement;
    expect(shape.className).toContain("group-aria-[current]:bg-primary");
    expect(cvs.className).toContain("aria-[current]:font-semibold");
  });

  it("marks the Profiles page the same way when it is open", async () => {
    nav.pathname = "/profiles/profile-1";
    renderWithProviders(<MainMenu />);
    const profiles = screen.getByRole("link", { name: "Profiles" });

    await waitFor(() => expect(profiles.getAttribute("aria-current")).toBe("true"));
    expect(screen.getByRole("link", { name: "CVs" }).getAttribute("aria-current")).toBeNull();
  });
});
