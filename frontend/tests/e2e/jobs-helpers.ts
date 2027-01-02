import { randomUUID } from "node:crypto";
import { type APIRequestContext, expect, type Page } from "@playwright/test";
import { waitForReact } from "./profile-helpers";
import { API_URL, createExampleCv, uniqueName } from "./resume-helpers";

// Shared by the end-to-end tests of Jobs. Every test makes its own profile, so its counts and its
// rows are its own. A job title that carries "e2e" gets the fictional offers of e2e_offers.py.

export type ListedOffer = {
  id: string;
  title: string;
  status: string;
  closed: boolean;
  group: { title: string; ad_count: number; ads: { id: string }[] } | null;
  links?: unknown[];
};

export type ProfileOffers = {
  counts: Record<string, number>;
  offers: ListedOffer[];
  work_country: string | null;
};

export type JobsProfile = { id: string; title: string };

/** A profile that lists the fictional offers of its own title, searched and ready to read. */
export async function readyProfile(
  request: APIRequestContext,
  { workCountry = "ES", marked = true, search = true } = {},
): Promise<JobsProfile> {
  const cv = await createExampleCv(request);
  const title = marked
    ? `e2e ${randomUUID().slice(0, 8)} Data engineer`
    : `Unmarked ${randomUUID()}`;
  const response = await request.post(`${API_URL}/search-profiles`, {
    data: {
      name: uniqueName("Jobs profile"),
      resume_id: cv.id,
      work_country: workCountry,
      job_titles: [{ title, synonyms: [] }],
      search_areas: { worldwide: true, regions: [], countries: [] },
    },
  });
  expect(response.status()).toBe(201);
  const profile = (await response.json()) as { id: string };
  if (search) await runSearch(request, profile.id);
  return { id: profile.id, title };
}

/** Starts a search of the profile and waits until it ends, as the API reports it. */
export async function runSearch(request: APIRequestContext, profileId: string) {
  const started = await request.post(`${API_URL}/search-profiles/${profileId}/searches`);
  expect(started.status()).toBe(202);
  const { id } = (await started.json()) as { id: string };
  await expect
    .poll(
      async () =>
        ((await (await request.get(`${API_URL}/searches/${id}`)).json()) as { status: string })
          .status,
      { timeout: 60_000 },
    )
    .not.toBe("running");
}

/** The offers of a profile as the API lists them: the source of truth for the assertions. */
export async function listOffers(
  request: APIRequestContext,
  profileId: string,
): Promise<ProfileOffers> {
  const response = await request.get(`${API_URL}/search-profiles/${profileId}/offers`);
  expect(response.status()).toBe(200);
  return (await response.json()) as ProfileOffers;
}

/** The offer with the title part, in the list of a profile. */
export async function offerTitled(request: APIRequestContext, profileId: string, part: string) {
  const found = (await listOffers(request, profileId)).offers.find((offer) =>
    offer.title.includes(part),
  );
  if (!found) throw new Error(`no offer titled with "${part}"`);
  return found;
}

/** The status of one offer in the API, polled until a mark has reached it. */
export async function expectStatusInApi(
  request: APIRequestContext,
  profileId: string,
  offerId: string,
  status: string,
) {
  await expect
    .poll(
      async () =>
        (await listOffers(request, profileId)).offers.find((o) => o.id === offerId)?.status,
      {
        timeout: 15_000,
      },
    )
    .toBe(status);
}

/** Opens the list of a profile with optional query text (for example "&tab=all"). */
export async function openJobs(page: Page, profileId: string, query = "") {
  await page.goto(`/jobs?profile=${profileId}${query}`);
  await waitForReact(page);
  await expect(page.getByRole("navigation", { name: "Offers by status" })).toBeVisible();
}

/** Opens an offer from its address, in a tab of the list. The open offer stays on screen. */
export async function openOffer(page: Page, profileId: string, tab: string, offerId: string) {
  await page.goto(`/jobs?profile=${profileId}&tab=${tab}&offer=${offerId}`);
  await waitForReact(page);
  await expect(page.locator("[data-offer-title]")).toBeVisible();
}

/** The link of a tab, for example "Saved 3". */
export function tabLink(page: Page, label: string) {
  return page.getByRole("navigation", { name: "Offers by status" }).getByRole("link", {
    name: new RegExp(`^${label} \\d+$`),
  });
}

/** The row of an offer in the list (its first ad for a group). */
export function rowOf(page: Page, id: string) {
  return page.locator(`li[data-row="${id}"]`);
}

/** Opens an offer from the list by clicking its row. */
export async function openRow(page: Page, id: string) {
  await expect(page.locator("li[data-row]").first()).toBeVisible();
  // The list draws 25 rows, then "Show more": the row is drawn only when it is among them.
  const more = page.getByRole("button", { name: "Show more", exact: true });
  for (let step = 0; step < 20 && (await rowOf(page, id).count()) === 0; step += 1) {
    if ((await more.count()) === 0) break;
    await more.click();
  }
  await rowOf(page, id).locator("a").click();
  await expect(page.locator("[data-offer-title]")).toBeVisible();
}

/** Every count of a tab is the count of the API, so the tabs show what was marked. */
export async function expectTabCounts(page: Page, counts: Record<string, number>) {
  await expect(tabLink(page, "New")).toHaveText(`New ${counts.new}`);
  await expect(tabLink(page, "Saved")).toHaveText(`Saved ${counts.saved}`);
  await expect(tabLink(page, "Applied")).toHaveText(`Applied ${counts.applied}`);
  await expect(tabLink(page, "Interview")).toHaveText(`Interview ${counts.interview}`);
  await expect(tabLink(page, "All")).toHaveText(
    `All ${Object.values(counts).reduce((a, b) => a + b, 0)}`,
  );
}

/** The "Status" list of an open offer: one of the statuses of its name. */
export async function chooseStatus(page: Page, label: string) {
  await page.getByRole("combobox", { name: "Status" }).click();
  await page.getByRole("option", { name: label, exact: true }).click();
}

/** Which ids are in the list of the tab, read from the rows on the page. */
export async function rowIds(page: Page): Promise<string[]> {
  return page
    .locator("li[data-row]")
    .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-row") ?? ""));
}

/** The pixels the page is wider than the window. Zero or less means no sideways scroll. */
export function overflowOf(page: Page): Promise<number> {
  return page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
}

/** Clicks "Show more" until every row of the list is drawn. */
export async function showAll(page: Page) {
  const more = page.getByRole("button", { name: "Show more", exact: true });
  for (let step = 0; step < 20 && (await more.count()) > 0; step += 1) await more.click();
}
