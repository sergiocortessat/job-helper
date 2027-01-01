import { expect, type Page, test } from "@playwright/test";
import {
  addValue,
  createProfileApi,
  fillRequired,
  openNewProfile,
  openParts,
  openProfile,
  profileNamesInApi,
  readProfile,
  saveProfile,
  waitForFormDrawn,
  waitForReact,
} from "./profile-helpers";
import { createExampleCv, horizontalOverflow, tabTo, uniqueName } from "./resume-helpers";

// The profile pages with the real API. Each test makes its own CV and profiles, and asserts only
// those: the database is shared, so the list may hold profiles of other tests.

// With CPU_THROTTLE=4 the page's processor is slowed down, to see the tests wait for the states
// and not for time. Off when the variable is not set.
test.beforeEach(async ({ page }) => {
  const rate = Number(process.env.CPU_THROTTLE ?? 0);
  if (!rate) return;
  const session = await page.context().newCDPSession(page);
  await session.send("Emulation.setCPUThrottlingRate", { rate });
});

const leaveDialog = (page: Page) =>
  page.getByRole("alertdialog", { name: "Leave without saving?" });

test("creates a profile with every kind of field, then edits and renames it", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const name = uniqueName("Full profile");
  await openNewProfile(page);
  await fillRequired(page, cv.name, name);
  await addValue(page, "Languages you accept", "English");
  await page.getByRole("checkbox", { name: "Remote", exact: true }).check();
  await addValue(page, "Countries", "ger");
  await expect(page.getByRole("button", { name: "Remove Germany" })).toBeVisible();
  await page.getByRole("button", { name: "Add a job title" }).click();
  await page.getByLabel("Job title", { exact: true }).nth(1).fill("Analytics engineer");
  await addValue(page, "Also search for", "Analytics");
  await addValue(page, "Words in the title", "intern");
  await page.getByLabel("Oldest offer, in days").fill("30");
  await page.getByRole("button", { name: "More filters" }).click();
  await addValue(page, "Sectors", "Retail");
  await page.getByLabel("In your words").fill("Pipelines and data quality");

  const id = await saveProfile(page);

  // Its own address, tab and title, with everything still there after a reload.
  await expect(page.getByRole("link", { name, exact: true })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(page).toHaveTitle("Profile - job-helper");
  await page.reload();
  await waitForReact(page);
  await expect(page.getByLabel("Profile name")).toHaveValue(name);
  await expect(page.getByLabel("Oldest offer, in days")).toHaveValue("30");
  await expect(page.getByRole("button", { name: "Remove Germany" })).toBeVisible();
  await expect(page.getByLabel("Job title", { exact: true }).nth(1)).toHaveValue(
    "Analytics engineer",
  );
  const saved = await readProfile(request, id);
  expect(saved.job_titles.map((job) => job.title)).toEqual(["Data engineer", "Analytics engineer"]);
  expect(saved.resume_id).toBe(cv.id);
  expect(saved.work_country).toBe("ES");
  expect(saved.search_areas.countries).toEqual(["DE"]);
  expect(saved.search_areas.regions).toEqual(["europe"]);

  // Edit one field and save.
  await page.getByLabel("In your words").fill("Pipelines, data quality and costs");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Your profile is saved.")).toBeVisible();
  await expect
    .poll(async () => (await readProfile(request, id)).looking_for)
    .toBe("Pipelines, data quality and costs");

  // Rename: the tab shows the new name without a reload.
  const renamed = `${name} renamed`;
  await page.getByLabel("Profile name").fill(renamed);
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByRole("link", { name: renamed, exact: true })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(page.getByRole("link", { name, exact: true })).toHaveCount(0);
  expect((await readProfile(request, id)).name).toBe(renamed);
  expect(await profileNamesInApi(request)).toContain(renamed);
});

test("a name that another profile has, and a change made in another tab, overwrite nothing", async ({
  browser,
  request,
}) => {
  const cv = await createExampleCv(request);
  const taken = await createProfileApi(request, cv.id, uniqueName("Taken profile"));
  const mine = await createProfileApi(request, cv.id, uniqueName("Own profile"));
  const context = await browser.newContext();
  const first = await context.newPage();
  const second = await context.newPage();
  await openProfile(first, mine.id);
  await openProfile(second, mine.id);

  // The second tab takes the name of another profile: the API refuses it, and keeps the text.
  await second.getByLabel("Profile name").fill(taken.name);
  await second.getByRole("button", { name: "Save profile" }).click();
  await expect(
    second.getByText("Another profile has this name. Choose a different one."),
  ).toBeVisible();
  expect((await readProfile(request, mine.id)).name).toBe(mine.name);
  await expect(second.getByLabel("Profile name")).toHaveValue(taken.name);

  // The first tab saves a change; the second tab's save then says it changed, and overwrites nothing.
  await first.getByLabel("In your words").fill("Changed in the first tab");
  await saveProfile(first);
  await second.getByLabel("Profile name").fill(uniqueName("Second tab"));
  await second.getByRole("button", { name: "Save profile" }).click();
  await expect(second.getByText("This profile changed somewhere else")).toBeVisible();
  expect((await readProfile(request, mine.id)).looking_for).toBe("Changed in the first tab");

  await second.getByRole("button", { name: "Load the saved version" }).click();
  await expect(second.getByText("This profile changed somewhere else")).toHaveCount(0);
  await expect(second.getByLabel("In your words")).toHaveValue("Changed in the first tab");
  await context.close();
});

test("a menu link asks, and keep editing keeps the text; discard leaves", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  await openProfile(page, profile.id);
  await page.getByLabel("In your words").fill("Typed, not saved");

  await page.getByRole("link", { name: "CVs", exact: true }).click();
  await expect(leaveDialog(page)).toBeVisible();
  await leaveDialog(page).getByRole("button", { name: "Keep editing" }).click();
  await expect(leaveDialog(page)).toHaveCount(0);
  await expect(page).toHaveURL(new RegExp(`/profiles/${profile.id}$`));
  await expect(page.getByLabel("In your words")).toHaveValue("Typed, not saved");

  await page.getByRole("link", { name: "CVs", exact: true }).click();
  await leaveDialog(page).getByRole("button", { name: "Discard changes" }).click();
  await expect(page).toHaveURL(/\/cvs$/);
  expect((await readProfile(request, profile.id)).looking_for).toBe(profile.looking_for);
});

test("the back button asks, and discard changes goes back without the typed text", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  await openProfile(page, profile.id);
  // An in-app link to a new profile, so that Back goes inside the app, where the page can ask.
  await page.getByRole("link", { name: "New profile", exact: true }).click();
  await expect(page).toHaveURL(/\/profiles\/new$/);
  await waitForReact(page);
  const typed = uniqueName("Back typed");
  await page.getByLabel("Profile name").fill(typed);

  // The browser does not finish the going back while the page asks, so do not wait for it.
  await page.evaluate(() => history.back());
  await expect(leaveDialog(page)).toBeVisible();
  await expect(page).toHaveURL(/\/profiles\/new$/);
  await leaveDialog(page).getByRole("button", { name: "Discard changes" }).click();

  await expect(page).toHaveURL(new RegExp(`/profiles/${profile.id}$`));
  expect(await profileNamesInApi(request)).not.toContain(typed);
});

/** The API refuses one sector of "More filters", as a save does for a value it cannot keep. */
async function refuseSector(page: Page) {
  await page.route("**/search-profiles", (route) => {
    if (route.request().method() !== "POST") return route.continue();
    return route.fulfill({
      status: 422,
      headers: { "access-control-allow-origin": "http://localhost:3101" },
      json: {
        error: {
          code: "INVALID_SEARCH_PROFILE",
          message: "The profile has problems",
          details: [{ field: "filters.excluded_sectors.0", message: "it cannot be kept" }],
        },
      },
    });
  });
}

test("'More filters' opens for its error and the link reaches the field on desktop", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  const cv = await createExampleCv(request);
  await openNewProfile(page);
  await fillRequired(page, cv.name, uniqueName("Filters"));
  await page.getByRole("button", { name: "More filters" }).click();
  await addValue(page, "Sectors", "Retail");
  // Folded again before the save, so that only the error can open it.
  await page.getByRole("button", { name: "More filters (1)" }).click();
  await refuseSector(page);

  // The folded part opens by itself, and the notice's link reaches the box inside it.
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByRole("button", { name: "More filters (1)" })).toHaveAttribute(
    "aria-expanded",
    "true",
  );
  await page.getByRole("link", { name: "Sectors", exact: true }).click();
  await expect(page.getByLabel("Sectors")).toBeFocused();
});

test("'More filters' opens for its error and the link reaches the field on the phone", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 375, height: 800 });
  const cv = await createExampleCv(request);
  await openNewProfile(page);
  await fillRequired(page, cv.name, uniqueName("Filters phone"));
  await page.getByRole("button", { name: "More filters" }).click();
  await addValue(page, "Sectors", "Retail");
  await page.getByRole("button", { name: "More filters (1)" }).click();
  await refuseSector(page);

  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByRole("button", { name: /^Skip offers with/ })).toHaveAttribute(
    "aria-expanded",
    "true",
  );
  await expect(page.getByRole("button", { name: "More filters (1)" })).toHaveAttribute(
    "aria-expanded",
    "true",
  );
  await page.getByRole("link", { name: "Sectors", exact: true }).click();
  await expect(page.getByLabel("Sectors")).toBeFocused();
});

test("adds a country by typing, and Whole world clears it", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  await openProfile(page, profile.id);

  await addValue(page, "Countries", "ger");
  await expect(page.getByRole("button", { name: "Remove Germany" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Whole world", exact: true })).not.toBeChecked();

  await page.getByRole("checkbox", { name: "Whole world", exact: true }).check();
  await expect(page.getByRole("button", { name: "Remove Germany" })).toHaveCount(0);
  await expect(page.getByRole("checkbox", { name: "Europe", exact: true })).not.toBeChecked();

  await saveProfile(page);
  expect((await readProfile(request, profile.id)).search_areas).toEqual({
    worldwide: true,
    regions: [],
    countries: [],
  });
});

test("keyboard only at 320 px creates and saves a profile", async ({ page, request }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  const cv = await createExampleCv(request);
  const name = uniqueName("Keyboard profile");
  await page.goto("/profiles/new");
  await waitForFormDrawn(page);

  // Each folded part opens with Enter on its button; then the fields are reached with Tab.
  const openWithKeys = async (part: RegExp) => {
    const trigger = page.getByRole("button", { name: part });
    await tabTo(page, trigger);
    if ((await trigger.getAttribute("aria-expanded")) !== "true")
      await page.keyboard.press("Enter");
  };
  await openWithKeys(/^Basics/);
  await tabTo(page, page.getByLabel("Profile name"));
  await page.keyboard.type(name);

  await tabTo(page, page.getByRole("combobox", { name: "CV to compare with" }));
  await page.keyboard.press("Enter");
  await page.getByRole("option", { name: cv.name, exact: true }).focus();
  await page.keyboard.press("Enter");

  await tabTo(page, page.getByRole("combobox", { name: "You work from" }));
  await page.keyboard.press("Enter");
  await page.keyboard.type("Spain");
  await page.keyboard.press("Enter");

  await openWithKeys(/^Job titles/);
  await tabTo(page, page.getByLabel("Job title", { exact: true }).first());
  await page.keyboard.type("Keyboard engineer");

  await tabTo(page, page.getByRole("button", { name: "Save profile" }));
  await page.keyboard.press("Enter");

  await expect(page.getByText("Your profile is saved.")).toBeVisible();
  await expect(page).toHaveURL(/\/profiles\/[0-9a-f-]{36}$/);
  const id = page.url().split("/").pop() as string;
  expect((await readProfile(request, id)).name).toBe(name);
});

test("with no CV, the list and the new page ask for one", async ({ page }) => {
  // The database keeps the CVs of other tests, so the list of CVs is answered here.
  await page.route("**/resumes", (route) => route.fulfill({ json: [] }));
  await page.route("**/search-profiles", (route) => {
    if (route.request().method() === "GET") return route.fulfill({ json: [] });
    return route.continue();
  });

  await page.goto("/profiles");
  await expect(page.getByRole("heading", { name: "First, save a CV" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Import CV", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "New profile", exact: true })).toHaveCount(0);

  await page.goto("/profiles/new");
  await expect(page.getByRole("heading", { name: "First, save a CV" })).toBeVisible();
});

test("leaves no profile text in storage, addresses, titles or console and calls only this machine", async ({
  page,
  request,
  context,
}) => {
  const cv = await createExampleCv(request);
  const name = uniqueName("Storage profile");
  const words = uniqueName("Secret words");
  // Listened to from before the first page, so everything sent and printed is watched.
  const messages: string[] = [];
  page.on("console", (message) => messages.push(message.text()));
  page.on("pageerror", (error) => messages.push(error.message));
  const hosts = new Set<string>();
  page.on("request", (req) => hosts.add(new URL(req.url()).hostname));

  await openNewProfile(page);
  await fillRequired(page, cv.name, name);
  await addValue(page, "Words in the title", words);
  const id = await saveProfile(page);
  await page.reload();
  await expect(page.getByLabel("Profile name")).toHaveValue(name);

  // The address holds the id only, and the tab title no profile text.
  expect(new URL(page.url()).pathname).toBe(`/profiles/${id}`);
  expect(await page.title()).toBe("Profile - job-helper");

  // Every text field asks the browser not to remember it. The hidden inputs of the lists and the
  // checkboxes are not fields that a person types in.
  const autocomplete = await page
    .locator("input:not([type=checkbox]):not([id$='-hidden-input']), textarea")
    .evaluateAll((fields) => fields.map((f) => f.getAttribute("autocomplete")));
  expect(autocomplete.length).toBeGreaterThan(0);
  expect(autocomplete.filter((value) => value !== "off")).toEqual([]);

  const stored = await page.evaluate(async () => {
    const idb: string[] = [];
    for (const info of await indexedDB.databases()) {
      if (!info.name) continue;
      const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const open = indexedDB.open(info.name as string);
        open.onsuccess = () => resolve(open.result);
        open.onerror = () => reject(open.error);
      });
      for (const store of Array.from(db.objectStoreNames)) {
        const all = await new Promise<unknown[]>((resolve, reject) => {
          const req = db.transaction(store).objectStore(store).getAll();
          req.onsuccess = () => resolve(req.result);
          req.onerror = () => reject(req.error);
        });
        idb.push(JSON.stringify(all));
      }
      db.close();
    }
    return [JSON.stringify(localStorage), JSON.stringify(sessionStorage), ...idb].join("\n");
  });
  const cookies = (await context.cookies()).map((c) => `${c.name}=${c.value}`).join("\n");
  for (const text of [stored, cookies, page.url(), await page.title(), messages.join("\n")]) {
    expect(text).not.toContain(name);
    expect(text).not.toContain(words);
  }
  for (const host of hosts) expect(["localhost", "127.0.0.1"]).toContain(host);
});

test("with a CV, the list offers New profile as a link to the new form", async ({
  page,
  request,
}) => {
  await createExampleCv(request);
  await page.goto("/profiles");
  await expect(page.getByRole("link", { name: "New profile", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "First, save a CV" })).toHaveCount(0);
});

test("choosing another profile tab with unsaved changes asks first", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id, uniqueName("Tab first"));
  const second = await createProfileApi(request, cv.id, uniqueName("Tab second"));
  await openProfile(page, first.id);
  await page.getByLabel("In your words").fill("Typed in the first profile");

  await page.getByRole("link", { name: second.name, exact: true }).click();
  await expect(leaveDialog(page)).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/profiles/${first.id}$`));

  await leaveDialog(page).getByRole("button", { name: "Keep editing" }).click();
  await expect(leaveDialog(page)).toHaveCount(0);
  await expect(page.getByLabel("In your words")).toHaveValue("Typed in the first profile");

  await page.getByRole("link", { name: second.name, exact: true }).click();
  await leaveDialog(page).getByRole("button", { name: "Discard changes" }).click();
  await expect(page).toHaveURL(new RegExp(`/profiles/${second.id}$`));
  await expect(page.getByLabel("Profile name")).toHaveValue(second.name);
  expect((await readProfile(request, first.id)).looking_for).toBe(first.looking_for);
});

test("after a new profile is saved, the focus is on its title and Back does not return to the form", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  await page.goto("/profiles");
  await expect(page.getByRole("link", { name: "New profile", exact: true })).toBeVisible();
  await page.getByRole("link", { name: "New profile", exact: true }).click();
  await expect(page).toHaveURL(/\/profiles\/new$/);
  await waitForFormDrawn(page);
  await openParts(page);
  await expect(page.getByLabel("Profile name")).toBeVisible();
  const name = uniqueName("Focus profile");
  await fillRequired(page, cv.name, name);

  const id = await saveProfile(page);
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();

  // Back does not return to the form of the new profile: it leaves that address.
  await page.goBack();
  await expect(page).not.toHaveURL(/\/profiles\/new$/);
  expect((await readProfile(request, id)).name).toBe(name);
});

test("very long texts make no sideways scroll at 320 px", async ({ page, request }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  const cv = await createExampleCv(request);
  // A name of 100 characters, and words that do not break: in a job title and in a value.
  const name = `${uniqueName("Long")} `.padEnd(100, "n").slice(0, 100);
  const longWord = "Supercalifragilistic".repeat(3);
  await openNewProfile(page);
  await fillRequired(page, cv.name, name);
  await page.getByLabel("Job title", { exact: true }).first().fill(`Data ${longWord}`);
  await addValue(page, "Words in the title", longWord);
  await expect(page.getByLabel("Profile name")).toHaveValue(name);
  expect(await horizontalOverflow(page)).toBe(0);

  const id = await saveProfile(page);
  await expect(page.getByLabel("Profile name")).toHaveValue(name);
  expect(await horizontalOverflow(page)).toBe(0);
  expect((await readProfile(request, id)).name).toBe(name);

  await page.goto("/profiles");
  await expect(page.getByRole("link", { name, exact: true }).first()).toBeVisible();
  expect(await horizontalOverflow(page)).toBe(0);
});
