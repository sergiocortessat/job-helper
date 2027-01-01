// @vitest-environment jsdom
import { onlineManager, useIsFetching } from "@tanstack/react-query";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProfileSection } from "@/features/profiles/sections/profile-section";
import en from "../../../locales/en.json" with { type: "json" };
import { deferred, json, requestsOf, routes, type Step, writesOf } from "../helpers/fetch-steps";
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
const PROFILE_TWO = summaryOf(profileOf({ id: "profile-2", name: "Second profile" }));

const name = () => screen.getByLabelText("Profile name") as HTMLInputElement;
const save = () =>
  screen.getByRole("button", { name: en.ProfileForm.bar.save }) as HTMLButtonElement;

/** How many requests are still running, for a test that waits for the last answer. */
function Fetching() {
  return <output data-testid="fetching">{useIsFetching()}</output>;
}

/** Opens the saved profile, and waits until its form is on screen. */
async function openSaved(profile = profileOf(), extra: Record<string, Step | Step[]> = {}) {
  const fetchMock = routes({
    [ONE]: () => json(200, profile),
    [LIST]: () => json(200, [summaryOf(profileOf()), PROFILE_TWO]),
    [RESUMES]: () => json(200, CVS),
    ...extra,
  });
  renderWithProviders(
    <>
      <ProfileSection id="profile-1" />
      <Fetching />
    </>,
  );
  await screen.findByLabelText("Profile name");
  return fetchMock;
}

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  onlineManager.setOnline(true);
  router.push.mockClear();
});

describe("a CV that is not in the list", () => {
  it("is shown as its own choice, not as another CV or as empty", async () => {
    await openSaved(profileOf({ resume_id: "resume-gone" }));

    const select = screen.getByRole("combobox", { name: en.ProfileForm.fields.resumeId });
    expect(select.textContent).toContain(en.ProfileForm.missingCv);
    expect(select.textContent).not.toContain(SAMPLE_RESUME.name);
  });

  it("keeps its id when the profile is saved", async () => {
    const fetchMock = await openSaved(profileOf({ resume_id: "resume-gone" }), {
      [REVISE]: () => json(200, profileOf({ resume_id: "resume-gone", version: 2 })),
    });
    fireEvent.change(name(), { target: { value: "Renamed profile" } });
    fireEvent.click(save());

    await screen.findByText(en.ProfileForm.saved);
    const [request] = fetchMock.mock.calls
      .map(([input]) => input as Request)
      .filter((input) => input.method === "POST");
    expect(JSON.parse(await request.text()).resume_id).toBe("resume-gone");
  });
});

describe("Whole world", () => {
  it("clears a country that was typed but not chosen", async () => {
    await openSaved();
    const countries = screen.getByLabelText(en.ProfileForm.fields.countries) as HTMLInputElement;
    fireEvent.change(countries, { target: { value: "Spa" } });
    expect(countries.value).toBe("Spa");

    fireEvent.click(screen.getByRole("checkbox", { name: en.ProfileForm.regions.worldwide }));

    expect(countries.value).toBe("");
  });
});

describe("a refresh of the list that fails", () => {
  it("keeps the tabs and the form on screen", async () => {
    const fetchMock = await openSaved(profileOf(), {
      [REVISE]: () => json(200, profileOf({ name: "Renamed profile", version: 2 })),
      [LIST]: [
        () => json(200, [summaryOf(profileOf()), PROFILE_TWO]),
        () => json(500, apiError("DATABASE_UNAVAILABLE")),
      ],
    });
    fireEvent.change(name(), { target: { value: "Renamed profile" } });
    fireEvent.click(save());
    await screen.findByText(en.ProfileForm.saved);

    await waitFor(() =>
      expect(requestsOf(fetchMock).filter(({ path }) => path === "/search-profiles")).toHaveLength(
        2,
      ),
    );
    // The failed answer has arrived.
    await waitFor(() => expect(screen.getByTestId("fetching").textContent).toBe("0"));
    expect(screen.queryAllByRole("link", { name: "Second profile" })).toHaveLength(1);
    expect(screen.queryByText(en.ProfilesPage.listFailed)).toBeNull();
    expect(name().value).toBe("Renamed profile");
  });
});

describe("a save that is running", () => {
  it("locks the form until the answer arrives", async () => {
    const answer = deferred();
    await openSaved(profileOf(), { [REVISE]: () => answer.response() });
    fireEvent.change(name(), { target: { value: "Renamed profile" } });
    fireEvent.click(save());

    await waitFor(() => expect(name().readOnly).toBe(true));
    expect(save().disabled || save().getAttribute("aria-disabled") === "true").toBe(true);

    answer.answer(json(200, profileOf({ name: "Renamed profile", version: 2 })));
    await screen.findByText(en.ProfileForm.saved);
    expect(name().readOnly).toBe(false);
  });

  it("does not bring the person back when the save ends after they left", async () => {
    const answer = deferred();
    const fetchMock = await openSaved(profileOf(), { [REVISE]: () => answer.response() });
    fireEvent.change(name(), { target: { value: "Renamed profile" } });
    fireEvent.click(save());
    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));

    // The person chooses another tab while the save runs, and then leaves.
    fireEvent.click(screen.getByRole("link", { name: "Second profile" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText(en.ProfileForm.discard.savingText)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));
    expect(router.push).toHaveBeenCalledWith("/profiles/profile-2");

    answer.answer(json(200, profileOf({ name: "Renamed profile", version: 2 })));
    // The save is over: the form is no longer locked. The page still shows no saved message.
    await waitFor(() => expect(name().readOnly).toBe(false));
    expect(screen.queryByText(en.ProfileForm.saved)).toBeNull();
    expect(router.push).toHaveBeenCalledTimes(1);
  });
});
