import { type APIRequestContext, expect, type Page, test } from "@playwright/test";
import { createProfileApi, openProfile, type SavedProfile } from "./profile-helpers";
import { API_URL, axeOf, createExampleCv, tabTo, uniqueName } from "./resume-helpers";

// Fewer waits: a saved item is drawn from the copy of the visit before, and asked again. Every
// test holds answers back with `page.route` and checks the order and the number of requests, never
// the time. The browser calls the API at port 8100 and the web app is at localhost:3101.

const PROFILE_PAGE = (id: string) => new RegExp(`localhost:3101/(en/)?profiles/${id}(\\?|$)`);
const CV_PAGE = (id: string) => new RegExp(`localhost:3101/(en/)?cvs/${id}(\\?|$)`);
const PROFILE_API = (id: string) => new RegExp(`/search-profiles/${id}$`);
const PROFILE_LIST_API = /\/search-profiles$/;

/**
 * Every request that is not a prefetch, in order: "page /path" for the web app and
 * "api METHOD /path" for the API. The scripts of a page are left out: one may load after the
 * form is drawn.
 */
function recordRequests(page: Page): string[] {
  const log: string[] = [];
  page.on("request", (request) => {
    if (request.headers()["next-router-prefetch"]) return;
    const url = new URL(request.url());
    if (url.pathname.startsWith("/_next/")) return;
    if (url.port === "8100") log.push(`api ${request.method()} ${url.pathname}`);
    else if (url.port === "3101") log.push(`page ${url.pathname}`);
  });
  return log;
}

/** Holds every answer that matches `pattern` until `release()` is called. */
async function hold(page: Page, pattern: RegExp) {
  let open!: () => void;
  const gate = new Promise<void>((resolve) => {
    open = resolve;
  });
  await page.route(pattern, async (route) => {
    await gate;
    await route.continue();
  });
  return { release: open };
}

/** Holds the answer of a request until `release()`, then answers it with `status`. */
async function holdWithStatus(page: Page, pattern: RegExp, status: number) {
  let open!: () => void;
  const gate = new Promise<void>((resolve) => {
    open = resolve;
  });
  await page.route(pattern, async (route) => {
    await gate;
    await route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "SERVER_ERROR", message: "Fictional failure" } }),
    });
  });
  return { release: open };
}

/** A change of a profile made through the API, as another browser would save it. */
async function reviseProfile(request: APIRequestContext, profile: SavedProfile, name: string) {
  const response = await request.post(`${API_URL}/search-profiles/${profile.id}/revise`, {
    data: {
      version: profile.version,
      name,
      resume_id: profile.resume_id,
      work_country: profile.work_country,
      job_titles: profile.job_titles,
      filters: (profile as { filters?: unknown }).filters ?? {},
      search_areas: profile.search_areas,
      looking_for: profile.looking_for,
    },
  });
  expect(response.status()).toBe(200);
  return (await response.json()) as SavedProfile;
}

/** The CV or profile tab of the header, by its name. */
const tab = (page: Page, name: string) => page.getByRole("link", { name, exact: true });

// --- 1. The request of an item starts with the page, and there is exactly one -----------------

test("another profile: its request starts while the page answer is held, and there is one", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  const log = recordRequests(page);
  const heldPage = await hold(page, PROFILE_PAGE(other.id));

  await tab(page, other.name).click();
  await expect
    .poll(() => log.filter((line) => line.includes(`/search-profiles/${other.id}`)))
    .toHaveLength(1);
  expect(log).toContain(`page /profiles/${other.id}`);
  heldPage.release();

  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);
  expect(log.filter((line) => line.includes(`/search-profiles/${other.id}`))).toEqual([
    `api GET /search-profiles/${other.id}`,
  ]);
});

test("another profile: with the API held, the page is drawn and the one request is still made", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  const log = recordRequests(page);
  const heldApi = await hold(page, PROFILE_API(other.id));

  await tab(page, other.name).click();
  await expect.poll(() => log.filter((line) => line.startsWith("api GET"))).toHaveLength(1);
  await expect(page).toHaveURL(new RegExp(`/profiles/${other.id}$`));
  heldApi.release();

  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);
  expect(log.filter((line) => line.includes(`/search-profiles/${other.id}`))).toHaveLength(1);
});

test("a CV: its request starts while the page answer is held, and there is one", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  await page.goto("/cvs");
  const log = recordRequests(page);
  const heldPage = await hold(page, CV_PAGE(cv.id));

  await page.locator("main li").filter({ hasText: cv.name }).getByRole("link").click();
  await expect.poll(() => log.filter((line) => line.includes(`/resumes/${cv.id}`))).toHaveLength(1);
  heldPage.release();

  await expect(page.getByLabel("Full name")).toBeVisible();
  expect(log.filter((line) => line.includes(`/resumes/${cv.id}`))).toHaveLength(1);
});

// --- 2. "Profiles" the first time: the list, then the page and the item together ----------------

test("Profiles the first time: the list comes first, then the page and the item", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  await createProfileApi(request, cv.id);
  const list = (await (await request.get(`${API_URL}/search-profiles`)).json()) as SavedProfile[];
  const firstId = list[0].id;
  const log = recordRequests(page);
  const heldList = await hold(page, PROFILE_LIST_API);

  await page.goto("/profiles");
  await expect
    .poll(() => log.filter((line) => line.startsWith("api GET /search-profiles")))
    .toHaveLength(1);
  expect(log.some((line) => line.includes(`/profiles/${firstId}`))).toBe(false);
  heldList.release();

  await expect(page).toHaveURL(new RegExp(`/profiles/${firstId}$`));
  await expect(page.getByLabel("Profile name")).toBeVisible();
  const itemRequests = log.filter((line) => line.includes(`/search-profiles/${firstId}`));
  expect(itemRequests).toHaveLength(1);
  expect(log.indexOf(`api GET /search-profiles`)).toBeLessThan(
    log.indexOf(`api GET /search-profiles/${firstId}`),
  );
});

// --- 3. Second visit: no page request, the form is drawn, the API is asked -----------------------

test("second visit: no page request, the form is drawn while the API is held, and the API is asked", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  await tab(page, other.name).click();
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

  const log = recordRequests(page);
  const heldApi = await hold(page, PROFILE_API(first.id));
  await tab(page, first.name).click();

  await expect(page.getByLabel("Profile name")).toHaveValue(first.name);
  await expect
    .poll(() => log.filter((line) => line.includes(`/search-profiles/${first.id}`)))
    .toHaveLength(1);
  // The page itself is not asked again: the copy of its visit is drawn.
  expect(log.filter((line) => line.startsWith("page"))).toEqual([]);
  heldApi.release();
});

// --- 4. The same profile changed through the API between visits ---------------------------------

test("changed through the API: a clean form ends with the newer version", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  await tab(page, other.name).click();
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

  const newName = uniqueName("Revised profile");
  await reviseProfile(request, first, newName);
  await tab(page, first.name).click();

  await expect(page.getByLabel("Profile name")).toHaveValue(newName);
});

test("changed through the API: typed text stays, the notice appears, and a save does not overwrite", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  await tab(page, other.name).click();
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

  const heldApi = await hold(page, PROFILE_API(first.id));
  await tab(page, first.name).click();
  await expect(page.getByLabel("Profile name")).toHaveValue(first.name);
  await page.getByLabel("Profile name").fill("Typed by the person");

  const apiName = uniqueName("Changed elsewhere");
  await reviseProfile(request, first, apiName);
  heldApi.release();

  await expect(
    page.getByRole("heading", { name: "This profile changed somewhere else" }),
  ).toBeVisible();
  await expect(page.getByLabel("Profile name")).toHaveValue("Typed by the person");

  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(
    page.getByRole("heading", { name: "This profile changed somewhere else" }),
  ).toBeVisible();
  expect((await (await request.get(`${API_URL}/search-profiles/${first.id}`)).json()).name).toBe(
    apiName,
  );
});

// --- 5. "Checking for changes…" and the layout ---------------------------------------------------

for (const width of [320, 1280]) {
  test(`at ${width} px the form does not move while the check runs or when it ends`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    const cv = await createExampleCv(request);
    const first = await createProfileApi(request, cv.id);
    const other = await createProfileApi(request, cv.id);
    await openProfile(page, first.id);
    await tab(page, other.name).click();
    await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

    const held = await hold(page, PROFILE_API(first.id));
    await tab(page, first.name).click();
    const field = page.getByLabel("Profile name");
    await expect(field).toHaveValue(first.name);
    const before = await field.boundingBox();

    await expect(page.getByText("Checking for changes…")).toBeVisible({ timeout: 10_000 });
    const during = await field.boundingBox();
    held.release();
    await expect(page.getByText("Checking for changes…")).toHaveCount(0);
    const after = await field.boundingBox();

    expect(during).toEqual(before);
    expect(after).toEqual(before);
  });
}

for (const colorScheme of ["light", "dark"] as const) {
  test(`${colorScheme}: axe is clean while checking and with the "could not check" notice`, async ({
    page,
    request,
  }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    const cv = await createExampleCv(request);
    const first = await createProfileApi(request, cv.id);
    const other = await createProfileApi(request, cv.id);
    await openProfile(page, first.id);
    await tab(page, other.name).click();
    await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

    const held = await hold(page, PROFILE_API(first.id));
    await tab(page, first.name).click();
    await expect(page.getByText("Checking for changes…")).toBeVisible({ timeout: 10_000 });
    expect((await axeOf(page)).violations, "axe while checking").toEqual([]);
    held.release();

    const failing = await holdWithStatus(page, PROFILE_API(other.id), 500);
    await tab(page, other.name).click();
    failing.release();
    await expect(
      page.getByText("The app could not check for changes. What you see may be old."),
    ).toBeVisible({ timeout: 30_000 });
    expect((await axeOf(page)).violations, "axe with the notice").toEqual([]);
  });
}

// --- 6. Reload: no copy is left, and the storage holds nothing of the item -----------------------

test("reload: no copy is left, and the storage holds nothing of a profile or a CV", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, profile.id);
  await tab(page, other.name).click();
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

  const stored = await page.evaluate(() =>
    JSON.stringify({ local: localStorage, session: sessionStorage }),
  );
  for (const text of [profile.name, profile.id, other.name, other.id, cv.name, cv.id]) {
    expect(stored).not.toContain(text);
  }

  const held = await hold(page, PROFILE_API(other.id));
  await page.reload();
  // Nothing is drawn from memory: the form waits for the API.
  await expect(page.getByLabel("Profile name")).toHaveCount(0);
  held.release();
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);
});

// --- 7. Back and Forward, and the actions that request nothing ------------------------------------

test("Back and Forward between two profiles request no page", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  await tab(page, other.name).click();
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

  const log = recordRequests(page);
  await page.evaluate(() => history.back());
  await expect(page.getByLabel("Profile name")).toHaveValue(first.name);
  await page.evaluate(() => history.forward());
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);

  expect(log.filter((line) => line.startsWith("page"))).toEqual([]);
});

test("the current tab, a modified click and a tap stopped by the dialog request nothing", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  const log = recordRequests(page);

  // The current tab: a click on itself.
  await tab(page, first.name).click();
  // A modified click opens another tab; the page of this tab asks nothing for the other profile.
  const popupPromise = page
    .context()
    .waitForEvent("page", { timeout: 5000 })
    .catch(() => null);
  await tab(page, other.name).click({ modifiers: ["ControlOrMeta"] });
  await (await popupPromise)?.close();

  expect(log.filter((line) => line.includes(`/search-profiles/${other.id}`))).toEqual([]);
  expect(log.filter((line) => line.startsWith("page"))).toEqual([]);
});

test("a tap stopped by the unsaved-changes dialog requests nothing", async ({
  browser,
  request,
}) => {
  const context = await browser.newContext({
    hasTouch: true,
    isMobile: true,
    viewport: { width: 390, height: 800 },
  });
  const page = await context.newPage();
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  await page.getByLabel("Profile name").fill("Unsaved change");
  const log = recordRequests(page);

  await tab(page, other.name).tap();
  await expect(page.getByRole("alertdialog", { name: "Leave without saving?" })).toBeVisible();
  await page.getByRole("alertdialog").getByRole("button", { name: "Keep editing" }).tap();

  expect(log.filter((line) => line.includes(`/search-profiles/${other.id}`))).toEqual([]);
  expect(log.filter((line) => line.startsWith("page"))).toEqual([]);
  await context.close();
});

// --- 8. Keyboard only at 320 px -----------------------------------------------------------------

test("keyboard only at 320 px: open, go back, Try again", async ({ page, request }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);
  await page.getByRole("link", { name: other.name, exact: true }).focus();

  // Open the other profile from its tab, with Enter only. Going back is the tab of the first one.
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);
  await tabTo(page, tab(page, first.name));
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Profile name")).toHaveValue(first.name);

  // The check of the first profile fails; Try again, with the keyboard, asks once more.
  await page.route(PROFILE_API(first.id), (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "SERVER_ERROR", message: "Fictional failure" } }),
    }),
  );
  await tabTo(page, tab(page, other.name));
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Profile name")).toHaveValue(other.name);
  await tabTo(page, tab(page, first.name));
  await page.keyboard.press("Enter");
  await expect(
    page.getByText("The app could not check for changes. What you see may be old."),
  ).toBeVisible({ timeout: 30_000 });
  await page.unroute(PROFILE_API(first.id));

  await tabTo(page, page.getByRole("button", { name: "Try again" }).first());
  await page.keyboard.press("Enter");
  await expect(
    page.getByText("The app could not check for changes. What you see may be old."),
  ).toHaveCount(0, { timeout: 30_000 });
});
