// @vitest-environment jsdom

import { onlineManager } from "@tanstack/react-query";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import { json, routes } from "../helpers/fetch-steps";
import { router } from "../helpers/navigation-mock";
import { profileOf, summaryOf } from "../helpers/profile-fixtures";
import { cleanup, renderWithProviders, stubBrowser } from "../helpers/render";
import { SAMPLE_RESUME } from "../helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("../helpers/navigation-mock"));
vi.mock("next/navigation", () => import("../helpers/navigation-mock"));

const ONE = "GET /search-profiles/profile-1";
const LIST = "GET /search-profiles";
const RESUMES = "GET /resumes";

const languages = () =>
  screen.getByRole("combobox", { name: "Languages you accept" }) as HTMLInputElement;

/** The saved profile with English only, so the other languages are still offered. */
async function openForm() {
  const profile = profileOf({
    filters: { ...profileOf().filters, accepted_languages: ["en"] },
  });
  routes({
    [ONE]: () => json(200, profile),
    [LIST]: () => json(200, [summaryOf(profile)]),
    [RESUMES]: () => json(200, [{ id: SAMPLE_RESUME.id, name: SAMPLE_RESUME.name }]),
  });
  renderWithProviders(<ProfileSection id="profile-1" />);
  await screen.findByLabelText("Profile name");
}

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  onlineManager.setOnline(true);
  router.push.mockClear();
});

describe("a language typed in full and left", () => {
  it("is added when the focus leaves the box, and the text is cleared", async () => {
    await openForm();
    fireEvent.change(languages(), { target: { value: "French" } });
    fireEvent.blur(languages());

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Remove French", hidden: true })).toBeTruthy(),
    );
    expect(languages().value).toBe("");
  });

  it("is not added when it is not one of the names, and the text stays", async () => {
    await openForm();
    fireEvent.change(languages(), { target: { value: "Frenchy" } });
    fireEvent.blur(languages());

    expect(languages().value).toBe("Frenchy");
    expect(screen.queryByRole("button", { name: /^Remove Frenchy/, hidden: true })).toBeNull();
  });
});
