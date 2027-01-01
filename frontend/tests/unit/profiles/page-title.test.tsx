// @vitest-environment jsdom
import { onlineManager } from "@tanstack/react-query";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import en from "../../../locales/en.json" with { type: "json" };
import { json, routes } from "../helpers/fetch-steps";
import { router } from "../helpers/navigation-mock";
import { profileOf, summaryOf } from "../helpers/profile-fixtures";
import { cleanup, renderWithProviders, stubBrowser } from "../helpers/render";
import { apiError, SAMPLE_RESUME } from "../helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("../helpers/navigation-mock"));
vi.mock("next/navigation", () => import("../helpers/navigation-mock"));

const LIST = "GET /search-profiles";
const ONE = "GET /search-profiles/profile-1";
const REVISE = "POST /search-profiles/profile-1/revise";
const RESUMES = "GET /resumes";
const CVS = [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }];

const heading = () => screen.getByRole("heading", { level: 1 });
const jobTitle = () => screen.getByLabelText("Job title", { exact: true }) as HTMLInputElement;
const box = (label: string) => screen.getByRole("checkbox", { name: label });

/** The saved profile on the page, with the list and the CVs answering too. */
function openSaved(profile = profileOf(), extra: Record<string, unknown> = {}) {
  return routes({
    [ONE]: () => json(200, profile),
    [LIST]: () => json(200, [summaryOf(profile)]),
    [RESUMES]: () => json(200, CVS),
    ...extra,
  });
}

/** Waits until the form is on screen, so the title can be read. */
async function openPage() {
  renderWithProviders(<ProfileSection id="profile-1" />);
  await screen.findByLabelText("Profile name");
}

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  onlineManager.setOnline(true);
  router.replace.mockClear();
});

describe("the heading of a saved profile", () => {
  it("sums up the saved profile: titles, workplaces and places", async () => {
    openSaved();
    await openPage();
    expect(heading().textContent).toBe(
      "Data analyst, remote or hybrid, in Europe and the Netherlands",
    );
  });

  it("names countries by their plain name, with the article the locale gives them", async () => {
    openSaved(
      profileOf({ search_areas: { worldwide: false, regions: [], countries: ["NL", "ES"] } }),
    );
    await openPage();
    expect(heading().textContent).toBe(
      "Data analyst, remote or hybrid, in the Netherlands and Spain",
    );
  });

  it("does not change while a job title is typed", async () => {
    openSaved();
    await openPage();
    const before = heading().textContent;

    fireEvent.change(jobTitle(), { target: { value: "Typing a new title" } });

    expect(jobTitle().value).toBe("Typing a new title");
    expect(heading().textContent).toBe(before);
    expect(heading().textContent).not.toContain("Typing");
  });

  it("does not change when a region is ticked", async () => {
    openSaved();
    await openPage();
    const before = heading().textContent;

    fireEvent.click(box("Asia"));

    expect(box("Asia").getAttribute("aria-checked")).toBe("true");
    expect(heading().textContent).toBe(before);
  });

  it("changes when the profile is saved", async () => {
    const saved = profileOf({
      job_titles: [{ title: "Analyst", synonyms: [] }],
      version: 2,
    });
    openSaved(profileOf(), { [REVISE]: () => json(200, saved) });
    await openPage();

    fireEvent.change(jobTitle(), { target: { value: "Analyst" } });
    expect(heading().textContent).toBe(
      "Data analyst, remote or hybrid, in Europe and the Netherlands",
    );
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.save }));

    await waitFor(() =>
      expect(heading().textContent).toBe(
        "Analyst, remote or hybrid, in Europe and the Netherlands",
      ),
    );
  });

  it("is not changed by a save that the API rejects", async () => {
    openSaved(profileOf(), {
      [REVISE]: () => json(500, apiError("DATABASE_UNAVAILABLE")),
    });
    await openPage();
    const before = heading().textContent;

    fireEvent.change(jobTitle(), { target: { value: "Rejected title" } });
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.save }));

    expect(await screen.findByText(en.ProfileNotice.databaseDown.heading)).toBeTruthy();
    expect(heading().textContent).toBe(before);
  });
});
