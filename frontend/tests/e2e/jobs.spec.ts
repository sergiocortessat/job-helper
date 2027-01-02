import { type APIRequestContext, expect, test } from "@playwright/test";
import {
  expectStatusInApi,
  expectTabCounts,
  type JobsProfile,
  listOffers,
  offerTitled,
  openJobs,
  openOffer,
  openRow,
  readyProfile,
  rowIds,
  rowOf,
  showAll,
  tabLink,
} from "./jobs-helpers";
import { API_URL } from "./resume-helpers";

// Jobs with the real API, in the desktop layout. Each test makes its own profile and offers, so
// the counts it reads are its own. Every mark is checked in the API, not only on the page.

const MARK_PATH = /\/offers\/[0-9a-f-]{36}\/mark$/;

async function statusOfOffer(request: APIRequestContext, id: string): Promise<string> {
  const response = await request.get(`${API_URL}/offers/${id}`);
  expect(response.status()).toBe(200);
  return ((await response.json()) as { status: string }).status;
}

/** The offer of a filler row, which has one ad and no group. */
async function fillerOf(request: APIRequestContext, profile: JobsProfile, number: number) {
  return offerTitled(request, profile.id, `Filler Project ${String(number).padStart(2, "0")}`);
}

test("marks move an offer through the statuses, the tabs and the counts, and a reload keeps them", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 1);
  await openJobs(page, profile.id);
  await openRow(page, offer.id);

  // A mark that leaves the tab opens the next row on desktop: each step opens its offer again.
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "saved");
  await expectTabCounts(page, (await listOffers(request, profile.id)).counts);
  await openOffer(page, profile.id, "all", offer.id);
  await page.getByRole("button", { name: "I applied", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "applied");
  await openOffer(page, profile.id, "all", offer.id);
  await page.getByRole("button", { name: "I have an interview", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "interview");
  await openOffer(page, profile.id, "all", offer.id);
  await page.getByRole("button", { name: "I got an offer", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "offer");
  await openOffer(page, profile.id, "all", offer.id);

  // The offer has its own "Status" list, after the one of the filters.
  await page.getByRole("combobox", { name: "Status" }).last().click();
  await page.getByRole("option", { name: "They said no", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "rejected");

  await expectTabCounts(page, (await listOffers(request, profile.id)).counts);
  // After a reload, the offer is in All with its status, and not in New any more.
  await openJobs(page, profile.id, "&tab=all");
  await openOffer(page, profile.id, "all", offer.id);
  await expect(page.getByRole("combobox", { name: "Status" }).last()).toContainText("They said no");
  await expectStatusInApi(request, profile.id, offer.id, "rejected");
});

test("Not for me and Undo bring one offer back to the status it had", async ({ page, request }) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 2);
  await openJobs(page, profile.id);
  await openRow(page, offer.id);

  await page.getByRole("button", { name: "Not for me", exact: true }).click();
  await expect(page.getByText(/is not for you\./).first()).toBeVisible();
  await expectStatusInApi(request, profile.id, offer.id, "dismissed");
  await expect(rowOf(page, offer.id)).toHaveCount(0);

  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "new");
  await expect(rowOf(page, offer.id)).toBeVisible();
});

test("Not for me on a group dismisses exactly its ads, and Undo returns them as one row", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const group = (await listOffers(request, profile.id)).offers.find((offer) => offer.group);
  if (!group?.group) throw new Error("the fictional group is missing");
  const ads = group.group.ads.map((ad) => ad.id);
  const before = await listOffers(request, profile.id);
  const others = before.offers.filter((offer) => offer.id !== group.id);

  await openJobs(page, profile.id);
  await openRow(page, group.id);
  await page
    .getByRole("button", { name: `Not for me, all ${group.group.ad_count}`, exact: true })
    .click();
  await expect(page.getByText(/in its \d+ (cities|places)\./).first()).toBeVisible();
  await expect(rowOf(page, group.id)).toHaveCount(0);
  for (const ad of ads) await expect.poll(() => statusOfOffer(request, ad)).toBe("dismissed");
  // The other rows keep their status: only the ads of the group changed.
  for (const other of others) {
    expect(await statusOfOffer(request, other.id)).toBe(other.status);
  }

  await page.getByRole("button", { name: "Undo", exact: true }).click();
  await expect(page.getByText(/are back: New\./).first()).toBeVisible();
  for (const ad of ads) await expect.poll(() => statusOfOffer(request, ad)).toBe("new");
  await expect(rowOf(page, group.id)).toBeVisible();
});

test("Save on one city of a group saves only that ad, and the other ads stay in New", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const group = (await listOffers(request, profile.id)).offers.find((offer) => offer.group);
  if (!group?.group) throw new Error("the fictional group is missing");
  const ads = group.group.ads.map((ad) => ad.id);

  await openJobs(page, profile.id);
  await openRow(page, group.id);
  await page.getByRole("button", { name: "Save", exact: true }).click();

  await expectStatusInApi(request, profile.id, group.id, "saved");
  const statuses = await Promise.all(ads.map((id) => statusOfOffer(request, id)));
  expect(statuses.filter((status) => status === "saved")).toHaveLength(1);
  expect(statuses.filter((status) => status === "new")).toHaveLength(ads.length - 1);
});

test("Move back to New brings a dismissed offer back, from All", async ({ page, request }) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 3);
  await request.post(`${API_URL}/offers/${offer.id}/mark`, {
    data: { status: "dismissed", profile_id: profile.id },
  });
  await openJobs(page, profile.id, "&tab=all");
  await openRow(page, offer.id);

  await page.getByRole("button", { name: "Move back to New", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "new");
  await expect(page.getByText(/is now: New\./).first()).toBeVisible();
});

test("Move back to New of an offer this profile does not list as new says it went to Saved", async ({
  page,
  request,
}) => {
  const listing = await readyProfile(request);
  const offer = await fillerOf(request, listing, 4);
  await request.post(`${API_URL}/offers/${offer.id}/mark`, {
    data: { status: "dismissed", profile_id: listing.id },
  });
  // A profile that never searched: the offer is not new for it.
  const other = await readyProfile(request, { search: false });
  await openJobs(page, other.id, "&tab=all");
  await openRow(page, offer.id);

  await page.getByRole("button", { name: "Move back to New", exact: true }).click();
  await expectStatusInApi(request, other.id, offer.id, "saved");
  await expect(
    page.getByText(/went to Saved: this profile does not list it as new\./).first(),
  ).toBeVisible();
});

test("a mark that fails changes nothing on the page, and says so", async ({ page, request }) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 5);
  await openJobs(page, profile.id);
  const before = (await listOffers(request, profile.id)).counts;
  await expectTabCounts(page, before);
  await openRow(page, offer.id);

  await page.route(MARK_PATH, (route) => route.abort());
  await page.getByRole("button", { name: "Save", exact: true }).click();

  await expect(page.getByText(/could not be saved\. Nothing changed\./).first()).toBeVisible();
  await expect(rowOf(page, offer.id)).toBeVisible();
  await expectTabCounts(page, before);
  await expect(page.getByRole("button", { name: "Save", exact: true })).toBeVisible();
  await expectStatusInApi(request, profile.id, offer.id, "new");
});

test("two marks in a row each land on their own offer", async ({ page, request }) => {
  const profile = await readyProfile(request);
  const first = await fillerOf(request, profile, 6);
  const second = await fillerOf(request, profile, 7);
  await openJobs(page, profile.id);

  await openRow(page, first.id);
  await page.getByRole("button", { name: "Not for me", exact: true }).click();
  await expectStatusInApi(request, profile.id, first.id, "dismissed");
  await openRow(page, second.id);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expectStatusInApi(request, profile.id, second.id, "saved");
  expect(await statusOfOffer(request, first.id)).toBe("dismissed");
});

test("fast marks on two offers each land on its own offer", async ({ page, request }) => {
  const profile = await readyProfile(request);
  const first = await fillerOf(request, profile, 8);
  const second = await fillerOf(request, profile, 9);
  await openJobs(page, profile.id);

  await openRow(page, first.id);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  // The second offer is opened before the first mark has answered.
  await openRow(page, second.id);
  await page.getByRole("button", { name: "Save", exact: true }).click();

  await expectStatusInApi(request, profile.id, first.id, "saved");
  await expectStatusInApi(request, profile.id, second.id, "saved");
});

test("the same offer marked in two tabs of the browser ends with the last mark", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 10);
  await openJobs(page, profile.id);
  await openRow(page, offer.id);

  const other = await page.context().newPage();
  await openJobs(other, profile.id);
  await openRow(other, offer.id);

  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "saved");

  // The second tab still shows the old buttons, until it is reloaded.
  await other.reload();
  await expect(other.getByRole("button", { name: "I applied", exact: true })).toBeVisible();
  await other.getByRole("button", { name: "I applied", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "applied");
  await other.close();
});

test("the address keeps the tab and the offer; unknown codes are ignored", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 11);
  await openOffer(page, profile.id, "all", offer.id);
  await expect(page).toHaveURL(new RegExp(`offer=${offer.id}`));
  await expect(page).toHaveTitle("Jobs - job-helper");
  await expect(tabLink(page, "All")).toHaveAttribute("aria-current", "page");

  await page.reload();
  await expect(page.locator("[data-offer-title]")).toBeVisible();
  await expect(tabLink(page, "All")).toHaveAttribute("aria-current", "page");
  await expect(page).toHaveURL(new RegExp(`offer=${offer.id}`));

  await page.goto(`/jobs?profile=${profile.id}&tab=nonsense&status=zzz&country=QQ`);
  await expect(tabLink(page, "New")).toHaveAttribute("aria-current", "page");
  await expect(page).toHaveTitle("Jobs - job-helper");
});

test("an offer with HTML-like text shows it as text, and nothing runs", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const offer = await offerTitled(request, profile.id, "Markup Samples");
  const dialogs: string[] = [];
  page.on("dialog", (dialog) => {
    dialogs.push(dialog.message());
    void dialog.dismiss();
  });
  await openJobs(page, profile.id);
  await openRow(page, offer.id);

  await expect(page.getByText("<h1>This is not a heading</h1>")).toBeVisible();
  await expect(page.getByText('<script>alert("not run")</script>')).toBeVisible();
  await expect(page.getByRole("heading", { name: "This is not a heading" })).toHaveCount(0);
  await expect(page.locator("img[onerror]")).toHaveCount(0);
  expect(dialogs).toEqual([]);
});

test("links of an offer open in a new tab, safely", async ({ page, request }) => {
  const profile = await readyProfile(request);
  const offer = await offerTitled(request, profile.id, "Billing Platform");
  await openJobs(page, profile.id);
  await openRow(page, offer.id);

  const open = page.getByRole("link", { name: /^Open on / }).first();
  await expect(open).toHaveAttribute("target", "_blank");
  await expect(open).toHaveAttribute("rel", /noopener/);
  await expect(open).toHaveAttribute("rel", /noreferrer/);
  const href = await open.getAttribute("href");
  expect(href).toMatch(/^https?:\/\//);
});

test("states: no profile, no offers, no results with Clear filters, a load error and an offer gone", async ({
  page,
  request,
}) => {
  // No profile: the list of profiles is answered empty.
  await page.route(/\/search-profiles$/, (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: "[]" }),
  );
  await page.goto("/jobs");
  await expect(page.getByText("Create your first profile")).toBeVisible();
  await page.unroute(/\/search-profiles$/);

  const profile = await readyProfile(request);
  // No offers yet: the API answers no offer for the profile.
  await page.route(/\/search-profiles\/[0-9a-f-]{36}\/offers$/, (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        counts: { new: 0, saved: 0, applied: 0, interview: 0, offer: 0, rejected: 0, dismissed: 0 },
        offers: [],
        work_country: "ES",
      }),
    }),
  );
  await openJobs(page, profile.id);
  await expect(page.getByText("No offers yet")).toBeVisible();
  await page.unroute(/\/search-profiles\/[0-9a-f-]{36}\/offers$/);

  // A profile whose title no source answers: its New tab is empty, and the closed saved offer
  // that every profile lists stays in Saved.
  const empty = await readyProfile(request, { marked: false });
  await openJobs(page, empty.id);
  await expect(page.getByText("Nothing in this tab")).toBeVisible();

  // No results: the offers of the answer are all "saved", so a status filter for "They said no"
  // finds none, whatever other tests marked. Then Clear filters.
  await page.route(/\/search-profiles\/[0-9a-f-]{36}\/offers$/, async (route) => {
    const answer = (await (await route.fetch()).json()) as { offers: { status: string }[] };
    for (const offer of answer.offers) offer.status = "saved";
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(answer),
    });
  });
  await openJobs(page, profile.id, "&tab=all&status=rejected");
  await expect(page.getByText("No offers match your filters")).toBeVisible();
  await page.getByRole("button", { name: "Clear filters" }).click();
  await expect(page.getByText("No offers match your filters")).toHaveCount(0);
  await page.unroute(/\/search-profiles\/[0-9a-f-]{36}\/offers$/);

  // A load error: the list keeps its place in the page, and Try again draws it.
  let failing = true;
  await page.route(/\/search-profiles\/[0-9a-f-]{36}\/offers$/, (route) => {
    if (!failing) return route.continue();
    return route.fulfill({
      status: 500,
      contentType: "application/json",
      body: '{"error":{"code":"X","message":"Fictional"}}',
    });
  });
  await page.reload();
  await expect(page.getByRole("button", { name: "Try again" }).first()).toBeVisible();
  failing = false;
  await page.getByRole("button", { name: "Try again" }).first().click();
  await expect(tabLink(page, "New")).toBeVisible();

  // An offer that does not exist.
  await page.goto(`/jobs?profile=${profile.id}&offer=00000000-0000-4000-8000-00000000dead`);
  await expect(page.getByText("This offer no longer exists")).toBeVisible();
});

test("25 rows and more: the list shows the first 25 and Show more draws the rest", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const total = (await listOffers(request, profile.id)).counts.new;
  expect(total).toBeGreaterThan(25);
  await openJobs(page, profile.id);
  await expect(page.locator("li[data-row]")).toHaveCount(25);
  await page.getByRole("button", { name: "Show more", exact: true }).click();
  await expect(page.locator("li[data-row]")).toHaveCount(Math.min(50, total - 0));
});

// On the phone an opened offer is a new history entry, so Back and Forward move between the list and it.
test.describe("on the phone", () => {
  test.use({ viewport: { width: 375, height: 800 } });

  test("Back and Forward show the same list and offer", async ({ page, request }) => {
    const profile = await readyProfile(request);
    const offer = await fillerOf(request, profile, 12);
    await openJobs(page, profile.id);
    await showAll(page);
    const listed = await rowIds(page);
    await openRow(page, offer.id);
    await expect(page).toHaveURL(new RegExp(`offer=${offer.id}`));

    await page.goBack();
    await expect(page).not.toHaveURL(/offer=/);
    await expect.poll(() => rowIds(page)).toEqual(listed);
    await page.goForward();
    await expect(page).toHaveURL(new RegExp(`offer=${offer.id}`));
  });
});

test("the Status list sets every status of the offer, one after another", async ({
  page,
  request,
}) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 13);
  await openOffer(page, profile.id, "all", offer.id);
  // A new offer has no Status list: the first mark is a button.
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expectStatusInApi(request, profile.id, offer.id, "saved");
  await openOffer(page, profile.id, "all", offer.id);
  const steps: [string, string][] = [
    ["Applied", "applied"],
    ["Interview", "interview"],
    ["I got an offer", "offer"],
    ["They said no", "rejected"],
    ["Not for me", "dismissed"],
    ["Saved", "saved"],
  ];
  for (const [label, status] of steps) {
    await page.getByRole("combobox", { name: "Status" }).last().click();
    await page.getByRole("option", { name: label, exact: true }).click();
    await expectStatusInApi(request, profile.id, offer.id, status);
    await openOffer(page, profile.id, "all", offer.id);
  }
});

test("a shared address with the filters shows the same view", async ({ page, request }) => {
  const profile = await readyProfile(request);
  const offer = await fillerOf(request, profile, 14);
  await openOffer(page, profile.id, "all", offer.id);
  await page.goto(`/jobs?profile=${profile.id}&tab=all&status=saved&country=ES`);
  await expect(tabLink(page, "All")).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("combobox", { name: "Status" }).first()).toContainText("Saved");
  await expect(page.getByRole("combobox", { name: "Country" }).first()).toContainText("Spain");
  await expect(page).toHaveTitle("Jobs - job-helper");
});
