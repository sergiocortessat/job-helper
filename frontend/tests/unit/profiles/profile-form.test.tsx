// @vitest-environment jsdom
import { onlineManager } from "@tanstack/react-query";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, type Mock, vi } from "vitest";
import { NewProfileSection } from "@/features/profiles/sections/new-profile-section";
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
const LIST_OF_ONE = [summaryOf(profileOf())];

const name = () => screen.getByLabelText("Profile name") as HTMLInputElement;
const save = () => screen.getByRole("button", { name: en.ProfileForm.bar.save });
const box = (label: string) => screen.getByRole("checkbox", { name: label }) as HTMLInputElement;
const isChecked = (label: string) => box(label).getAttribute("aria-checked") === "true";

/** The saved profile, with the answers of its other requests. */
function openSaved(extra: Record<string, Step | Step[]> = {}, profile = profileOf()) {
  return routes({
    [ONE]: () => json(200, profile),
    [LIST]: () => json(200, LIST_OF_ONE),
    [RESUMES]: () => json(200, CVS),
    ...extra,
  });
}

async function openSavedForm(profile = profileOf()) {
  renderWithProviders(<ProfileSection id="profile-1" />);
  await screen.findByLabelText("Profile name");
  return profile;
}

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  onlineManager.setOnline(true);
  router.push.mockClear();
});

describe("where: the whole world and the regions clear each other", () => {
  it("choosing the whole world clears the regions and the countries", async () => {
    openSaved();
    await openSavedForm();
    expect(isChecked("Europe")).toBe(true);
    expect(screen.getByText("Netherlands")).toBeTruthy();

    fireEvent.click(box("Whole world"));

    expect(isChecked("Whole world")).toBe(true);
    expect(isChecked("Europe")).toBe(false);
    expect(screen.queryByText("Netherlands")).toBeNull();
  });

  it("choosing a region clears the whole world", async () => {
    openSaved({}, profileOf({ search_areas: { worldwide: true, regions: [], countries: [] } }));
    await openSavedForm();
    expect(isChecked("Whole world")).toBe(true);

    fireEvent.click(box("Asia"));

    expect(isChecked("Whole world")).toBe(false);
    expect(isChecked("Asia")).toBe(true);
  });

  it("adding a country clears the whole world", async () => {
    openSaved({}, profileOf({ search_areas: { worldwide: true, regions: [], countries: [] } }));
    await openSavedForm();
    const countries = screen.getByLabelText("Countries");
    fireEvent.change(countries, { target: { value: "Portugal" } });
    fireEvent.keyDown(countries, { key: "ArrowDown" });
    fireEvent.keyDown(countries, { key: "Enter" });

    expect(isChecked("Whole world")).toBe(false);
  });
});

describe("More filters", () => {
  it("starts folded and counts the values set inside it", async () => {
    openSaved();
    await openSavedForm();
    // Four values are set inside: description words, seniority, sectors and contract types.
    const more = screen.getByRole("button", { name: "More filters (4)" });
    expect(more.getAttribute("aria-expanded")).toBe("false");
  });

  it("has no number with no value inside", async () => {
    openSaved(
      {},
      profileOf({
        filters: {
          ...profileOf().filters,
          excluded_description_words: [],
          excluded_seniority: [],
          excluded_sectors: [],
          excluded_contract_types: [],
        },
      }),
    );
    await openSavedForm();
    expect(screen.getByRole("button", { name: en.ProfileForm.skip.more })).toBeTruthy();
  });

  it("opens by itself when a field inside has an error from the API", async () => {
    openSaved({
      [REVISE]: () =>
        json(
          400,
          apiError("INVALID_SEARCH_PROFILE", [
            { field: "body.filters.excluded_seniority.0", message: "bad" },
          ]),
        ),
    });
    await openSavedForm();
    fireEvent.change(name(), { target: { value: "Renamed profile" } });
    fireEvent.click(save());

    const more = await screen.findByRole("button", { name: "More filters (4)" });
    await waitFor(() => expect(more.getAttribute("aria-expanded")).toBe("true"));
  });
});

describe("saving", () => {
  it("sends one request for a double press", async () => {
    const answer = deferred();
    const fetchMock = openSaved({ [REVISE]: () => answer.response() });
    await openSavedForm();
    fireEvent.change(name(), { target: { value: "Renamed profile" } });

    fireEvent.click(save());
    fireEvent.click(save());

    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    expect(writesOf(fetchMock)).toEqual([
      { method: "POST", path: "/search-profiles/profile-1/revise" },
    ]);
    answer.answer(json(200, profileOf({ name: "Renamed profile", version: 2 })));
    expect(await screen.findByText(en.ProfileForm.saved)).toBeTruthy();
    expect(await screen.findByText(en.ProfileForm.saved)).toBeTruthy();
  });

  it("stores nothing in the browser storage and writes nothing to the console", async () => {
    openSaved({ [REVISE]: () => json(200, profileOf({ name: "Renamed profile", version: 2 })) });
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const logged = vi.spyOn(console, "error");
    const warned = vi.spyOn(console, "warn");
    await openSavedForm();
    fireEvent.change(name(), { target: { value: "Renamed profile" } });
    fireEvent.click(save());
    await screen.findByText(en.ProfileForm.saved);

    expect(setItem).not.toHaveBeenCalled();
    expect(logged).not.toHaveBeenCalled();
    expect(warned).not.toHaveBeenCalled();
  });

  it("sends nothing and says so when an age has letters", async () => {
    const fetchMock = openSaved();
    await openSavedForm();
    fireEvent.change(screen.getByLabelText(en.ProfileForm.fields.maxOfferAgeDays), {
      target: { value: "abc" },
    });
    fireEvent.click(save());

    expect(await screen.findByText("1 field needs a change")).toBeTruthy();
    expect(writesOf(fetchMock)).toEqual([]);
  });

  it("sends nothing when every job title is removed", async () => {
    const fetchMock = openSaved();
    await openSavedForm();
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.titles.remove }));
    fireEvent.click(save());

    expect(await screen.findByText("1 field needs a change")).toBeTruthy();
    expect(writesOf(fetchMock)).toEqual([]);
  });

  it("offers the saved version when the profile changed somewhere else", async () => {
    const fetchMock = openSaved({
      [REVISE]: () => json(409, apiError("SEARCH_PROFILE_CHANGED")),
    });
    await openSavedForm();
    fireEvent.change(name(), { target: { value: "My change" } });
    fireEvent.click(save());

    const load = await screen.findByRole("button", { name: en.ProfileNotice.changed.load });
    const before = writesOf(fetchMock).length;
    fireEvent.click(load);
    await waitFor(() =>
      expect(
        requestsOf(fetchMock).filter(
          ({ method, path }) => method === "GET" && path === "/search-profiles/profile-1",
        ).length,
      ).toBeGreaterThan(1),
    );
    expect(writesOf(fetchMock)).toHaveLength(before);
    // The saved version is put back, and what was typed is not kept.
    await waitFor(() => expect(name().value).toBe("Sample profile"));
  });

  it("keeps what was typed when the API does not answer", async () => {
    openSaved({ [REVISE]: new TypeError("Failed to fetch") });
    await openSavedForm();
    fireEvent.change(name(), { target: { value: "My change" } });
    fireEvent.click(save());

    expect(await screen.findByText(en.ProfileNotice.noAnswer.heading)).toBeTruthy();
    expect(name().value).toBe("My change");
  });
});

describe("unsaved changes", () => {
  it("has no unsaved changes after a change is put back", async () => {
    openSaved();
    await openSavedForm();
    fireEvent.change(name(), { target: { value: "Changed" } });
    expect(screen.getByText(en.ProfileForm.bar.changed)).toBeTruthy();

    fireEvent.change(name(), { target: { value: "Sample profile" } });

    expect(screen.queryByText(en.ProfileForm.bar.changed)).toBeNull();
    expect(screen.queryByRole("button", { name: en.ProfileForm.bar.save })).toBeNull();
  });

  it("discards the changes of a saved profile after asking", async () => {
    openSaved();
    await openSavedForm();
    fireEvent.change(name(), { target: { value: "Changed" } });
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.discard }));

    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Discard changes" }));

    await waitFor(() => expect(name().value).toBe("Sample profile"));
  });

  it("discarding a new profile goes back to the list of profiles", async () => {
    routes({ [LIST]: () => json(200, []), [RESUMES]: () => json(200, CVS) });
    renderWithProviders(<NewProfileSection />);
    fireEvent.change(await screen.findByLabelText("Profile name"), { target: { value: "Draft" } });
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.discard }));

    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Discard changes" }));

    expect(router.push).toHaveBeenCalledWith("/profiles");
  });
});

/** The body of the last request to `path`, as the API received it. */
async function sentBody(fetchMock: Mock, path: string): Promise<Record<string, unknown>> {
  const call = fetchMock.mock.calls.findLast(([input]) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
    return new URL(url).pathname === path;
  });
  const [input, init] = call ?? [];
  const text = init?.body ? String(init.body) : await (input as Request).text();
  return JSON.parse(text);
}

describe("the optional country", () => {
  const removeCountry = () => screen.getByRole("button", { name: "Remove Spain" });

  it("removing the country is an unsaved change, and Discard brings it back", async () => {
    openSaved();
    await openSavedForm();

    fireEvent.click(removeCountry());
    expect(screen.getByText(en.ProfileForm.bar.changed)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: en.ProfileForm.bar.discard }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Discard changes" }));

    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "You work from" }).textContent).toContain(
        "Spain",
      ),
    );
    expect(screen.queryByText(en.ProfileForm.bar.changed)).toBeNull();
  });

  it("sends null when the country is removed before saving", async () => {
    const fetchMock = openSaved({ [REVISE]: () => json(200, profileOf({ version: 2 })) });
    await openSavedForm();

    fireEvent.click(removeCountry());
    fireEvent.click(save());

    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    expect(
      (await sentBody(fetchMock, "/search-profiles/profile-1/revise")).work_country,
    ).toBeNull();
  });

  it("sends back null when the saved profile has no country", async () => {
    const noCountry = profileOf({ work_country: null });
    const fetchMock = openSaved(
      { [REVISE]: () => json(200, profileOf({ version: 2 })) },
      noCountry,
    );
    await openSavedForm(noCountry);
    fireEvent.change(name(), { target: { value: "Renamed profile" } });
    fireEvent.click(save());

    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    expect(
      (await sentBody(fetchMock, "/search-profiles/profile-1/revise")).work_country,
    ).toBeNull();
  });

  it("opens with no country and no remove button", async () => {
    const noCountry = profileOf({ work_country: null });
    openSaved({}, noCountry);
    await openSavedForm(noCountry);

    expect(screen.queryByRole("button", { name: "Remove Spain" })).toBeNull();
    expect(screen.getByRole("combobox", { name: "You work from" }).textContent).toContain(
      "Choose a country",
    );
  });
});
