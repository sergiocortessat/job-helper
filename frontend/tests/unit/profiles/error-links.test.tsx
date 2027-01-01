// @vitest-environment jsdom
import { onlineManager } from "@tanstack/react-query";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, type Mock, vi } from "vitest";
import { NewProfileSection } from "@/features/profiles/sections/new-profile-section";
import en from "../../../locales/en.json" with { type: "json" };
import { json, routes, writesOf } from "../helpers/fetch-steps";
import { router } from "../helpers/navigation-mock";
import { cleanup, renderWithProviders, stubBrowser } from "../helpers/render";
import { SAMPLE_RESUME } from "../helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("../helpers/navigation-mock"));
vi.mock("next/navigation", () => import("../helpers/navigation-mock"));

const LIST = "GET /search-profiles";
const RESUMES = "GET /resumes";
const CVS = [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }];

/** The error box that a failed save shows above the form. */
function errorBox() {
  const heading = screen.getByRole("heading", { name: "3 fields need a change" });
  return heading.closest("section") as HTMLElement;
}

/** Opens a new profile and presses "Save profile" with nothing typed. */
async function saveEmptyNewProfile() {
  renderWithProviders(<NewProfileSection />);
  await screen.findByLabelText("Profile name");
  fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.save }));
  return errorBox();
}

let fetchMock: Mock;

beforeEach(() => {
  stubBrowser(true);
  fetchMock = routes({ [LIST]: () => json(200, []), [RESUMES]: () => json(200, CVS) });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  onlineManager.setOnline(true);
  router.push.mockClear();
});

describe("the error box after saving an empty new profile", () => {
  it("takes the focus when the save fails", async () => {
    const box = await saveEmptyNewProfile();

    await waitFor(() => expect(document.activeElement).toBe(box));
  });

  it("links the four fields in the order they are on screen", async () => {
    const box = await saveEmptyNewProfile();
    const names = within(box)
      .getAllByRole("link")
      .map((link) => link.textContent);

    expect(names).toEqual([
      en.ProfileForm.fields.name,
      en.ProfileForm.fields.resumeId,
      "Job title 1",
    ]);
  });

  it("says three fields need a change", async () => {
    const box = await saveEmptyNewProfile();

    expect(within(box).getByRole("heading").textContent).toBe("3 fields need a change");
  });

  it("sends no request when the save is refused", async () => {
    await saveEmptyNewProfile();

    expect(writesOf(fetchMock)).toEqual([]);
  });

  it("moves the focus to the name when its link is followed", async () => {
    const box = await saveEmptyNewProfile();
    fireEvent.click(within(box).getByRole("link", { name: en.ProfileForm.fields.name }));

    expect(document.activeElement).toBe(screen.getByLabelText("Profile name"));
  });

  it("moves the focus to the CV when its link is followed", async () => {
    const box = await saveEmptyNewProfile();
    fireEvent.click(within(box).getByRole("link", { name: en.ProfileForm.fields.resumeId }));

    expect(document.activeElement).toBe(screen.getByLabelText(en.ProfileForm.fields.resumeId));
  });

  it("has no link to the country, which is optional", async () => {
    const box = await saveEmptyNewProfile();

    expect(within(box).queryByRole("link", { name: en.ProfileForm.fields.workCountry })).toBeNull();
  });

  it("moves the focus to the job title when its link is followed", async () => {
    const box = await saveEmptyNewProfile();
    fireEvent.click(within(box).getByRole("link", { name: "Job title 1" }));

    expect(document.activeElement).toBe(
      screen.getByLabelText(en.ProfileForm.fields.jobTitle, { exact: true }),
    );
  });
});
