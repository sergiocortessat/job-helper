import { expect, type Page, test } from "@playwright/test";
import {
  expectStatusInApi,
  listOffers,
  offerTitled,
  openJobs,
  openOffer,
  openRow,
  overflowOf,
  readyProfile,
  rowIds,
  rowOf,
  tabLink,
} from "./jobs-helpers";
import { API_URL, axeOf, tabTo } from "./resume-helpers";

// Jobs on the phone and on the desktop, with the real API: the layout, the places of the
// list, the messages and the keyboard. Each test makes its own profile.

const PHONE = { width: 375, height: 800 };
const SMALL_PHONE = { width: 320, height: 700 };
const DESKTOP = { width: 1280, height: 800 };

async function openGroup(page: Page, id: string) {
  await openRow(page, id);
  await expect(page.getByRole("button", { name: /^Not for me, all \d+$/ })).toBeVisible();
}

test.describe("phone", () => {
  test.use({ viewport: PHONE });

  test("opening an offer and going back keeps the place and the rows", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    await openJobs(page, profile.id);
    // Show more, so that the offer is far down the list.
    await page.getByRole("button", { name: "Show more", exact: true }).click();
    const offer = await offerTitled(request, profile.id, "Filler Project 30");
    const before = await page
      .locator("li[data-row]")
      .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-row")));
    await rowOf(page, offer.id).scrollIntoViewIfNeeded();
    const scroll = await page.evaluate(() => window.scrollY);

    await openRow(page, offer.id);
    await expect(page.locator("[data-offer-title]")).toBeVisible();
    expect(await overflowOf(page)).toBeLessThanOrEqual(0);

    await page.getByRole("link", { name: /^New offers$/ }).click();
    await expect(rowOf(page, offer.id)).toBeVisible();
    await expect
      .poll(() => page.evaluate(() => window.scrollY), { timeout: 5_000 })
      .toBeGreaterThanOrEqual(scroll - 2);
    const after = await page
      .locator("li[data-row]")
      .evaluateAll((rows) => rows.map((row) => row.getAttribute("data-row")));
    expect(after).toEqual(before);
    expect(await overflowOf(page)).toBeLessThanOrEqual(0);
  });

  test("a group shows its first city, and Show more draws the rest with the focus on the first new one", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    const group = (await listOffers(request, profile.id)).offers.find((offer) => offer.group);
    if (!group) throw new Error("the fictional group is missing");
    await openJobs(page, profile.id);
    await openGroup(page, group.id);

    const more = page.getByRole("button", { name: /^Show \d+ more$/ }).first();
    await expect(more).toBeVisible();
    const label = (await more.textContent()) ?? "";
    const hidden = Number(label.match(/\d+/)?.[0] ?? 0);
    expect(hidden).toBeGreaterThan(0);
    const shownBefore = await page.locator("main article a, main article li").count();
    await more.click();
    // The focus goes to the first entry that was drawn by the press.
    await expect
      .poll(() => page.evaluate(() => document.activeElement?.closest("article") !== null))
      .toBe(true);
    await expect(page.getByRole("button", { name: /^Show \d+ more$/ })).toHaveCount(0);
    await expect
      .poll(() => page.locator("main article a, main article li").count())
      .toBeGreaterThan(shownBefore);
  });

  test("on the phone, Back from an offer works from the keyboard", async ({ page, request }) => {
    const profile = await readyProfile(request);
    const [firstId] = await (async () => {
      await openJobs(page, profile.id);
      return rowIds(page);
    })();
    await tabTo(page, rowOf(page, firstId).locator("a"));
    await page.keyboard.press("Enter");
    await expect(page.locator("[data-offer-title]")).toBeVisible();
    await tabTo(page, page.getByRole("link", { name: /^New offers$/ }));
    await page.keyboard.press("Enter");
    await expect(rowOf(page, firstId)).toBeVisible();
    // Where the focus lands after Back is not fixed by the spec: it is never lost on the body.
    expect(await page.evaluate(() => document.activeElement?.tagName)).not.toBe("BODY");
  });

  test("a long title fits: the message is cut with an ellipsis, and nothing runs sideways", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    // The group whose title is longer than 60 characters.
    const group = (await listOffers(request, profile.id)).offers.find(
      (offer) => offer.group && offer.group.title.length > 60,
    );
    if (!group) throw new Error("the fictional long-title group is missing");
    await openJobs(page, profile.id);
    await openRow(page, group.id);

    await page.getByRole("button", { name: "Save", exact: true }).click();
    await expect(page.getByText(/…/).first()).toBeVisible();
    await expect(page.getByText(/…/).first()).toContainText("…");
    expect(await overflowOf(page)).toBeLessThanOrEqual(0);
  });
});

test.describe("several links", () => {
  test("at 375 px one link shows first, Show more draws the rest with the focus on the first new one; at 1280 px all show", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    const offer = await offerTitled(request, profile.id, "Billing Platform");
    // The source links of the offer, by the name of their source.
    const links = () => page.locator("main").getByRole("link", { name: /^(Jobicy|Himalayas)$/ });

    await page.setViewportSize(PHONE);
    await openOffer(page, profile.id, "new", offer.id);
    await expect(links()).toHaveCount(1);
    await page.getByRole("button", { name: "Show 2 more", exact: true }).click();
    await expect(links()).toHaveCount(3);
    await expect
      .poll(() => page.evaluate(() => document.activeElement?.closest("li") !== null))
      .toBe(true);

    await page.setViewportSize(DESKTOP);
    await expect(links()).toHaveCount(3);
    await expect(page.getByRole("button", { name: /^Show \d+ more$/ })).toHaveCount(0);
  });
});

test.describe("320 px", () => {
  test.use({ viewport: SMALL_PHONE });

  test("the age and an amount stay on one line at 320 px", async ({ page, request }) => {
    const profile = await readyProfile(request);
    const offer = await offerTitled(request, profile.id, "Northern Office");
    await openJobs(page, profile.id);
    await openRow(page, offer.id);
    // The age of the row and the salary of the open offer: each one line high.
    for (const text of [/days? ago|Today/, /\d{2},\d{3}/]) {
      const box = await page.getByText(text).first().boundingBox();
      expect(box?.height ?? 0).toBeLessThan(40);
    }
    expect(await overflowOf(page)).toBeLessThanOrEqual(0);
  });

  test("the status 'I got an offer' fits at 320 px, in the list and in the Status list", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    const offer = await offerTitled(request, profile.id, "Filler Project 14");
    await request.post(`${API_URL}/offers/${offer.id}/mark`, {
      data: { status: "offer", profile_id: profile.id },
    });
    await expectStatusInApi(request, profile.id, offer.id, "offer");
    await openOffer(page, profile.id, "all", offer.id);
    await expect(page.getByRole("combobox", { name: "Status" }).last()).toContainText(
      "I got an offer",
    );
    expect(await overflowOf(page)).toBeLessThanOrEqual(0);
    await page.getByRole("combobox", { name: "Status" }).last().click();
    await expect(page.getByRole("option", { name: "I got an offer", exact: true })).toBeVisible();
    expect(await overflowOf(page)).toBeLessThanOrEqual(0);
    await page.keyboard.press("Escape");
  });
});

test.describe("desktop", () => {
  test.use({ viewport: DESKTOP });

  test("the tabs stay at the top after scrolling down an offer, and the page title goes out of view", async ({
    page,
    request,
  }) => {
    await page.setViewportSize({ width: 1280, height: 500 });
    const profile = await readyProfile(request);
    const offer = await offerTitled(request, profile.id, "Filler Project 08");
    await openOffer(page, profile.id, "new", offer.id);
    const tabs = page.getByRole("navigation", { name: "Offers by status" });
    const heading = page.getByRole("heading", { level: 1 }).first();

    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(0);
    // The tabs keep their place at the top (a few pixels below the edge).
    expect((await tabs.boundingBox())?.y ?? 999).toBeLessThanOrEqual(16);
    expect((await heading.boundingBox())?.y ?? 0).toBeLessThan(0);

    await page.evaluate(() => window.scrollTo(0, 0));
    expect((await heading.boundingBox())?.y ?? -1).toBeGreaterThanOrEqual(0);
  });

  test("the list and the open offer are both on the page, side by side", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    const offer = await offerTitled(request, profile.id, "Filler Project 02");
    await openOffer(page, profile.id, "new", offer.id);
    const list = await page.locator("li[data-row]").first().boundingBox();
    const title = await page.locator("[data-offer-title]").boundingBox();
    expect(list).not.toBeNull();
    expect(title).not.toBeNull();
    expect((list?.x ?? 0) + (list?.width ?? 0)).toBeLessThanOrEqual(title?.x ?? 0);
  });

  test("a change of width keeps the open offer and does not ask for it again", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    const offer = await offerTitled(request, profile.id, "Filler Project 03");
    const asks: string[] = [];
    page.on("request", (req) => {
      if (req.url().includes(`/offers/${offer.id}`)) asks.push(req.method());
    });
    await openOffer(page, profile.id, "new", offer.id);
    await expect.poll(() => asks.length).toBeGreaterThan(0);
    const asked = asks.length;

    await page.setViewportSize(PHONE);
    await expect(page.locator("[data-offer-title]")).toBeVisible();
    await page.setViewportSize(DESKTOP);
    await expect(page.locator("[data-offer-title]")).toBeVisible();
    expect(asks.length).toBe(asked);
    await expect(page).toHaveURL(new RegExp(`offer=${offer.id}`));
  });
});

test.describe("keyboard", () => {
  test.use({ viewport: DESKTOP });

  test("open an offer, mark it and undo it with the keyboard; the focus is on Undo after Not for me", async ({
    page,
    request,
  }) => {
    const profile = await readyProfile(request);
    await openJobs(page, profile.id);
    // The first row of the list, so that it is on the page for the Tab presses.
    const [firstId] = await rowIds(page);
    const offer = { id: firstId };

    await tabTo(page, rowOf(page, offer.id).locator("a"));
    await page.keyboard.press("Enter");
    await expect(page.locator("[data-offer-title]")).toBeVisible();

    // The first row may be a group: its button says how many ads it dismisses.
    await tabTo(page, page.getByRole("button", { name: /^Not for me/ }).first());
    await page.keyboard.press("Enter");
    await expectStatusInApi(request, profile.id, offer.id, "dismissed");
    await expect(page.getByRole("button", { name: "Undo", exact: true })).toBeFocused();
    await expect(page.getByText(/is not for you/).first()).toBeVisible();

    await page.keyboard.press("Enter");
    await expectStatusInApi(request, profile.id, offer.id, "new");
  });

  test("the Status list opens and closes with the keyboard", async ({ page, request }) => {
    const profile = await readyProfile(request);
    const offer = await offerTitled(request, profile.id, "Filler Project 06");
    await openOffer(page, profile.id, "all", offer.id);
    const status = page.getByRole("combobox", { name: "Status" }).last();
    await status.focus();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("option").first()).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("option").first()).toHaveCount(0);
    await expect(status).toBeFocused();
  });
});

// The same pages, in light and dark, at 320 and 1280: no violation of WCAG 2.2 AA.
for (const colorScheme of ["light", "dark"] as const) {
  for (const width of [320, 1280]) {
    test(`${colorScheme} at ${width} px: the list, the offer, the Status list and a message are accessible`, async ({
      page,
      request,
    }) => {
      await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
      await page.setViewportSize({ width, height: 800 });
      const profile = await readyProfile(request);
      const offer = await offerTitled(request, profile.id, "Filler Project 07");
      // A status list exists for a saved offer and not for a new one.
      await request.post(`${API_URL}/offers/${offer.id}/mark`, {
        data: { status: "saved", profile_id: profile.id },
      });
      await openJobs(page, profile.id, "&tab=all");
      expect((await axeOf(page)).violations).toEqual([]);

      await openOffer(page, profile.id, "all", offer.id);
      expect((await axeOf(page)).violations).toEqual([]);

      await page.getByRole("combobox", { name: "Status" }).last().click();
      await expect(page.getByRole("option").first()).toBeVisible();
      expect((await axeOf(page)).violations).toEqual([]);
      await page.keyboard.press("Escape");

      await page
        .getByRole("button", { name: /^Not for me/ })
        .first()
        .click();
      await expect(page.getByText(/is not for you\./).first()).toBeVisible();
      expect((await axeOf(page)).violations).toEqual([]);
      expect(await tabLink(page, "All").count()).toBe(1);
    });
  }
}
