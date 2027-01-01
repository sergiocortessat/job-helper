import { type APIRequestContext, expect, type Page } from "@playwright/test";
import { API_URL, type SavedCv, unfold, uniqueName } from "./resume-helpers";

// Shared by the end-to-end tests of the profiles. Like the CV tests, every profile is fictional,
// has a random suffix in its name, and the tests assert only the rows they made.

export type SavedProfile = {
  id: string;
  name: string;
  version: number;
  resume_id: string;
  work_country: string | null;
  job_titles: { title: string; synonyms: string[] }[];
  search_areas: { worldwide: boolean; regions: string[]; countries: string[] };
  looking_for: string;
};

/** A profile made through the API, with one job title, Spain and Europe. */
export async function createProfileApi(
  request: APIRequestContext,
  resumeId: string,
  name = uniqueName("Test profile"),
): Promise<SavedProfile> {
  const response = await request.post(`${API_URL}/search-profiles`, {
    data: {
      name,
      resume_id: resumeId,
      work_country: "ES",
      job_titles: [{ title: "Data engineer", synonyms: [] }],
      search_areas: { worldwide: false, regions: ["europe"], countries: [] },
    },
  });
  expect(response.status()).toBe(201);
  return (await response.json()) as SavedProfile;
}

export async function readProfile(request: APIRequestContext, id: string): Promise<SavedProfile> {
  const response = await request.get(`${API_URL}/search-profiles/${id}`);
  expect(response.status()).toBe(200);
  return (await response.json()) as SavedProfile;
}

/** The names of all saved profiles in the API. */
export async function profileNamesInApi(request: APIRequestContext): Promise<string[]> {
  const response = await request.get(`${API_URL}/search-profiles`);
  return ((await response.json()) as { name: string }[]).map((profile) => profile.name);
}

/** The saved CVs, as the list of CVs of the API, to pick one by name. */
export async function cvsInApi(request: APIRequestContext): Promise<SavedCv[]> {
  const response = await request.get(`${API_URL}/resumes`);
  return (await response.json()) as SavedCv[];
}

/** Opens the page of a new profile and waits until its form is drawn. */
export async function openNewProfile(page: Page) {
  await page.goto("/profiles/new");
  await waitForFormDrawn(page);
  await openParts(page);
  await expect(page.getByLabel("Profile name")).toBeVisible();
}

/** The form is drawn once the API has answered: on the phone, its parts are buttons. */
export async function waitForFormDrawn(page: Page) {
  await waitForReact(page);
  await expect(
    page
      .getByRole("button", { name: /^Basics/ })
      .or(page.getByLabel("Profile name"))
      .first(),
  ).toBeVisible();
}

/** On the phone the parts of the form are folded: opens them all. Does nothing on desktop. */
export async function openParts(page: Page) {
  for (const part of [/^Basics/, /^Where/, /^What you want/, /^Job titles/, /^Skip offers with/]) {
    await unfold(page, part);
  }
}

/** Opens a saved profile from its address and waits for its form. */
export async function openProfile(page: Page, id: string) {
  await page.goto(`/profiles/${id}`);
  await waitForFormDrawn(page);
  await openParts(page);
  await expect(page.getByLabel("Profile name")).toBeVisible();
}

/** Until React has attached to the page: before that, a press or a click does nothing. */
export async function waitForReact(page: Page) {
  await page.waitForFunction(() =>
    [...document.querySelectorAll("button, input, select, textarea")].some((el) =>
      Object.keys(el).some((key) => key.startsWith("__reactProps")),
    ),
  );
}

/** Presses "Save profile" and waits until the saved profile is on its page. Returns its id. */
export async function saveProfile(page: Page): Promise<string> {
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Your profile is saved.")).toBeVisible();
  await expect(page).toHaveURL(/\/profiles\/[0-9a-f-]{36}$/);
  return page.url().split("/").pop() as string;
}

/** Types a value in a box of free values and presses Enter, which adds it. */
export async function addValue(page: Page, box: string | RegExp, value: string) {
  const input = page.getByLabel(box).last();
  await input.fill(value);
  await input.press("Enter");
}

/** Picks the CV of the list by its name. */
export async function chooseCv(page: Page, cvName: string) {
  await page.getByRole("combobox", { name: "CV to compare with" }).click();
  await page.getByRole("option", { name: cvName, exact: true }).click();
}

/** Picks the country the person works from by typing part of its name. */
export async function chooseWorkCountry(page: Page, country: string) {
  await page.getByRole("combobox", { name: "You work from" }).click();
  await page.getByRole("searchbox", { name: "You work from" }).fill(country);
  await page.getByRole("option", { name: country, exact: true }).click();
}

/** Fills what a new profile needs to be saved: a name, a CV, a country and a job title. */
export async function fillRequired(page: Page, cvName: string, name: string) {
  await page.getByLabel("Profile name").fill(name);
  await chooseCv(page, cvName);
  await chooseWorkCountry(page, "Spain");
  await page.getByLabel("Job title", { exact: true }).first().fill("Data engineer");
}
