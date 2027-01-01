import { expect, type Locator, type Page, test } from "@playwright/test";
import {
  chooseCv,
  createProfileApi,
  openProfile,
  type SavedProfile,
  saveProfile,
} from "./profile-helpers";
import {
  API_URL,
  axeOf,
  createExampleCv,
  horizontalOverflow,
  LOCAL_HOSTS,
  previewOf,
  type SavedCv,
  tabTo,
  unfold,
  uniqueName,
} from "./resume-helpers";

// Deleting a saved CV or profile in the browser. Every name is fictional and has a random suffix.
// Answers are held back with `page.route` when the test needs the order, and the tests check the
// requests that were sent, never the time.

type Kind = "CV" | "profile";

/** The DELETE of an item, as the browser sends it: the path with its version. */
const deleteUrl = (kind: "resumes" | "search-profiles", id: string) =>
  new RegExp(`/${kind}/${id}\\?version=`);
const PROFILE_PAGE = (id: string) => new RegExp(`localhost:3101/(en/)?profiles/${id}(\\?|$)`);

/** The tab of the header, by its name. */
const tab = (page: Page, name: string) => page.getByRole("link", { name, exact: true });

/** The question of the shared dialog for an item. */
const askedDialog = (page: Page, kind: Kind) =>
  page.getByRole("alertdialog", { name: `Delete this ${kind}?` });

/** Presses the button of the form that asks, and returns the dialog. */
async function askToDelete(page: Page, kind: Kind) {
  await page.getByRole("button", { name: `Delete ${kind}`, exact: true }).click();
  const dialog = askedDialog(page, kind);
  await expect(dialog).toBeVisible();
  return dialog;
}

/** Presses the delete button of the dialog. */
async function confirmDelete(dialog: Locator, kind: Kind) {
  await dialog.getByRole("button", { name: `Delete ${kind}`, exact: true }).click();
}

/** Holds every DELETE that matches until `release()`, then sends it. Other requests pass. */
async function holdDelete(page: Page, pattern: RegExp) {
  let open!: () => void;
  const gate = new Promise<void>((resolve) => {
    open = resolve;
  });
  await page.route(pattern, async (route) => {
    if (route.request().method() !== "DELETE") return route.fallback();
    await gate;
    await route.continue();
  });
  return { release: open };
}

/** Holds every request of a page that matches until `release()`. */
async function holdPage(page: Page, pattern: RegExp) {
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

/** Every request of a DELETE that matches fails before it reaches the API: no answer. */
async function abortDelete(page: Page, pattern: RegExp) {
  await page.route(pattern, (route) =>
    route.request().method() === "DELETE" ? route.abort() : route.fallback(),
  );
}

/** Every DELETE sent from the page, as "DELETE path", in order. */
function recordDeletes(page: Page): string[] {
  const log: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "DELETE") log.push(new URL(request.url()).pathname);
  });
  return log;
}

/**
 * The notice, in view and not under the save bar, the phone menu or the header. It checks the point
 * at the top of the notice, where a person reads the heading.
 */
async function expectNoticeReadable(notice: Locator) {
  await expect(notice).toBeInViewport();
  const covered = await notice.evaluate((el) => {
    const rect = el.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = Math.min(Math.max(rect.top + 12, 1), window.innerHeight - 1);
    const hit = document.elementFromPoint(x, y);
    return !(hit && el.contains(hit));
  });
  expect(covered, "the notice is under another element").toBe(false);
}

/** Scrolls to the end of the page, as a person who has filled a long form does. */
async function scrollToEnd(page: Page) {
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
}

/** A name the tests can find in every place where it must not be, with a distinctive word. */
const privateName = (label: string) => uniqueName(`${label} Zeta`);

/** A profile name that is long enough to wrap at 320 px. */
const longName = (label: string) =>
  uniqueName(`${label} senior data engineer for remote roles in several European countries`);

/** Opens a saved CV from its address. On the phone its parts are folded: opens the ones used here. */
async function openCv(page: Page, id: string) {
  await page.goto(`/cvs/${id}`);
  await expect(page.getByRole("button", { name: "Delete CV", exact: true })).toBeAttached();
  await unfold(page, /^Name of this CV/);
  await expect(page.getByLabel("Name", { exact: true })).toBeVisible();
}

/** Each test sets the theme before the page loads, so the colours are the ones of the mode. */
async function openIn(page: Page, mode: "light" | "dark") {
  await page.addInitScript((value) => localStorage.setItem("theme", value), mode);
}

/** The page of the last profile: the list is answered with none, in place of the shared database. */
async function answerProfileList(page: Page, body: unknown[]) {
  await page.route(/\/search-profiles$/, (route) =>
    route.request().method() === "GET"
      ? route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) })
      : route.fallback(),
  );
}

// --- 1. Deleting with the real API ----------------------------------------------------------------

test("a profile is deleted: gone from the list and after a reload; its address says it does not exist", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const first = await createProfileApi(request, cv.id);
  const other = await createProfileApi(request, cv.id);
  await openProfile(page, first.id);

  const dialog = await askToDelete(page, "profile");
  await confirmDelete(dialog, "profile");

  // The first remaining profile opens, with the message and the focus on its title.
  await expect(page).toHaveURL(/\/profiles\/[0-9a-f-]{36}$/);
  await expect(page.getByText(`“${first.name}” was deleted.`)).toBeVisible();
  await expect
    .poll(async () => (await request.get(`${API_URL}/search-profiles/${first.id}`)).status())
    .toBe(404);

  await page.reload();
  await expect(tab(page, first.name)).toHaveCount(0);
  await expect(tab(page, other.name)).toBeVisible();

  await page.goto(`/profiles/${first.id}`);
  await expect(page.getByText("This profile does not exist")).toBeVisible();
});

test("a CV that no profile uses is deleted: the list opens without it, also after a reload", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  await openCv(page, cv.id);

  const dialog = await askToDelete(page, "CV");
  await confirmDelete(dialog, "CV");

  await expect(page).toHaveURL(/\/cvs$/);
  await expect(page.getByText(`“${cv.name}” was deleted.`)).toBeVisible();
  await page.reload();
  await expect(page.locator("main li").filter({ hasText: cv.name })).toHaveCount(0);

  await page.goto(`/cvs/${cv.id}`);
  await expect(page.getByText("This CV does not exist")).toBeVisible();
});

test("the last profile: the page that says how to create one opens, with the message", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const only = await createProfileApi(request, cv.id);
  // The shared database holds other tests' profiles: the list answers with none, as if this were the last.
  await answerProfileList(page, []);
  await openProfile(page, only.id);

  const dialog = await askToDelete(page, "profile");
  await confirmDelete(dialog, "profile");

  await expect(page).toHaveURL(/\/profiles$/);
  await expect(page.getByRole("heading", { name: "Create your first profile" })).toBeVisible();
  await expect(page.getByText(`“${only.name}” was deleted.`)).toBeVisible();
  expect(await page.evaluate(() => document.activeElement?.tagName)).toBe("H1");
});

// --- 2. A CV in use, from the end of a long page ----------------------------------------------------

for (const width of [1280, 375]) {
  test(`a CV used by one profile: the notice is read from the end of the page at ${width} px, and the link opens the profile`, async ({
    page,
    request,
  }) => {
    await page.setViewportSize({ width, height: 800 });
    const cv = await createExampleCv(request);
    const profile = await createProfileApi(request, cv.id);
    await openCv(page, cv.id);
    // Unsaved change: the save bar stays on the screen.
    await page.getByLabel("Name", { exact: true }).fill(uniqueName("Edited CV"));
    await scrollToEnd(page);

    const dialog = await askToDelete(page, "CV");
    await confirmDelete(dialog, "CV");

    const notice = page.getByRole("region", { name: "This CV is in use" });
    await expect(notice).toBeFocused();
    await expectNoticeReadable(notice);
    await expect(notice.getByRole("link", { name: profile.name, exact: true })).toBeVisible();

    // The link asks about the unsaved change, as any link does, then opens the profile.
    await notice.getByRole("link", { name: profile.name, exact: true }).click();
    await page
      .getByRole("alertdialog", { name: "Leave without saving?" })
      .getByRole("button", { name: "Discard changes" })
      .click();
    await expect(page).toHaveURL(new RegExp(`/profiles/${profile.id}$`));
    await expect(page.getByLabel("Profile name")).toHaveValue(profile.name);
  });
}

test("a CV used by one profile: after choosing another CV in the profile, the CV can be deleted", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const other = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  await openCv(page, cv.id);
  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));
  await expect(page.getByRole("region", { name: "This CV is in use" })).toBeVisible();

  await openProfile(page, profile.id);
  await chooseCv(page, other.name);
  await saveProfile(page);

  await page.goto(`/cvs/${cv.id}`);
  await expect(page.getByLabel("Full name")).toBeVisible();
  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));
  await expect(page).toHaveURL(/\/cvs$/);
  await expect(page.getByText(`“${cv.name}” was deleted.`)).toBeVisible();
});

test("a CV used by several profiles: every name is listed, and after deleting them the CV can be deleted", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const profiles: SavedProfile[] = [];
  for (let i = 0; i < 3; i += 1)
    profiles.push(await createProfileApi(request, cv.id, longName("Several")));
  await openCv(page, cv.id);
  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));

  const notice = page.getByRole("region", { name: "This CV is in use" });
  await expect(notice).toBeFocused();
  await expect(notice.getByRole("link")).toHaveCount(3);
  for (const profile of profiles) {
    await expect(notice.getByRole("link", { name: profile.name, exact: true })).toBeVisible();
  }

  for (const profile of profiles) {
    const response = await request.get(`${API_URL}/search-profiles/${profile.id}`);
    const current = (await response.json()) as SavedProfile;
    const deleted = await request.delete(
      `${API_URL}/search-profiles/${profile.id}?version=${current.version}`,
    );
    expect(deleted.status()).toBe(204);
  }

  await page.reload();
  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));
  await expect(page).toHaveURL(/\/cvs$/);
  await expect(page.getByText(`“${cv.name}” was deleted.`)).toBeVisible();
});

// --- 3. Other refusals: changed somewhere else, and no answer ---------------------------------------

test("changed in another tab: the notice is read and focused, what was typed stays, and nothing was deleted", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  await openCv(page, cv.id);
  const typed = uniqueName("Typed here");
  await page.getByLabel("Name", { exact: true }).fill(typed);

  // Another tab saves a change of the same CV through the API.
  const otherName = uniqueName("Saved elsewhere");
  const revised = await request.post(`${API_URL}/resumes/${cv.id}/revise`, {
    data: { version: cv.version, name: otherName, content: await previewOf(request) },
  });
  expect(revised.status()).toBe(200);

  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));

  const notice = page.getByRole("region", { name: "This CV changed somewhere else" });
  await expect(notice).toBeFocused();
  await expectNoticeReadable(notice);
  await expect(page.getByLabel("Name", { exact: true })).toHaveValue(typed);
  const still = await request.get(`${API_URL}/resumes/${cv.id}`);
  expect(still.status()).toBe(200);
  expect(((await still.json()) as SavedCv).name).toBe(otherName);
});

test("no answer: the notice is read and focused, what was typed stays", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  await openCv(page, cv.id);
  const typed = uniqueName("Typed while offline");
  await page.getByLabel("Name", { exact: true }).fill(typed);
  await abortDelete(page, deleteUrl("resumes", cv.id));

  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));

  const notice = page.getByRole("region", { name: "The API did not answer" });
  await expect(notice).toBeFocused();
  await expectNoticeReadable(notice);
  await expect(page.getByLabel("Name", { exact: true })).toHaveValue(typed);
});

// --- 4. A link or Back pressed while the DELETE is held back ----------------------------------------

test("a link pressed while the DELETE is held, with the page of the link slow: the person ends on the page they chose", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const deleted = await createProfileApi(request, cv.id);
  const chosen = await createProfileApi(request, cv.id);
  await openProfile(page, deleted.id);
  const deletes = recordDeletes(page);
  const heldDelete = await holdDelete(page, deleteUrl("search-profiles", deleted.id));
  const heldPage = await holdPage(page, PROFILE_PAGE(chosen.id));

  await askToDelete(page, "profile").then((dialog) => confirmDelete(dialog, "profile"));
  await expect.poll(() => deletes).toHaveLength(1);
  await tab(page, chosen.name).click();
  // The link's page is held: the person waits on the page they chose while the DELETE is held.
  await expect(page.getByLabel("Profile name")).toHaveValue(deleted.name);

  heldDelete.release();
  heldPage.release();

  await expect(page.getByLabel("Profile name")).toHaveValue(chosen.name);
  await expect(page).toHaveURL(new RegExp(`/profiles/${chosen.id}$`));
  expect(deletes).toHaveLength(1);
  await expect
    .poll(async () => (await request.get(`${API_URL}/search-profiles/${deleted.id}`)).status())
    .toBe(404);
  await expect(page.getByText(`“${deleted.name}” was deleted.`)).toHaveCount(0);
});

test("Back pressed while the DELETE is held: the person ends on the page they went back to", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const before = await createProfileApi(request, cv.id);
  const deleted = await createProfileApi(request, cv.id);
  await openProfile(page, before.id);
  await tab(page, deleted.name).click();
  await expect(page.getByLabel("Profile name")).toHaveValue(deleted.name);
  const heldDelete = await holdDelete(page, deleteUrl("search-profiles", deleted.id));
  const heldPage = await holdPage(page, PROFILE_PAGE(before.id));

  await askToDelete(page, "profile").then((dialog) => confirmDelete(dialog, "profile"));
  await page.goBack();
  heldDelete.release();
  heldPage.release();

  await expect(page).toHaveURL(new RegExp(`/profiles/${before.id}$`));
  await expect(page.getByLabel("Profile name")).toHaveValue(before.name);
  await expect
    .poll(async () => (await request.get(`${API_URL}/search-profiles/${deleted.id}`)).status())
    .toBe(404);
});

// --- 5. Unsaved changes: the question says so, nothing asks again after deleting --------------------

test("unsaved changes: the question says they will be lost, and nothing asks again after deleting", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  await openProfile(page, profile.id);
  await page.getByLabel("Profile name").fill(uniqueName("Unsaved"));

  const dialog = await askToDelete(page, "profile");
  await expect(dialog.getByText("Your unsaved changes will be lost.")).toBeVisible();
  await confirmDelete(dialog, "profile");

  await expect(page).not.toHaveURL(new RegExp(`/profiles/${profile.id}$`));
  await expect(page.getByRole("alertdialog", { name: "Leave without saving?" })).toHaveCount(0);
  await expect(page.getByText(`“${profile.name}” was deleted.`)).toBeVisible();
});

// --- 6. Keyboard only at 320 px -----------------------------------------------------------------------

test("keyboard only at 320 px: reach the button, cancel with Escape (focus back on the button), then delete", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  const cv = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  await openProfile(page, profile.id);
  const button = page.getByRole("button", { name: "Delete profile", exact: true });

  await tabTo(page, button);
  await page.keyboard.press("Enter");
  const dialog = askedDialog(page, "profile");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused();

  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(button).toBeFocused();
  await expect
    .poll(async () => (await request.get(`${API_URL}/search-profiles/${profile.id}`)).status())
    .toBe(200);

  await page.keyboard.press("Enter");
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(dialog.getByRole("button", { name: "Delete profile", exact: true })).toBeFocused();
  await page.keyboard.press("Enter");

  await expect(page.getByText(`“${profile.name}” was deleted.`)).toBeVisible();
  await expect
    .poll(async () => (await request.get(`${API_URL}/search-profiles/${profile.id}`)).status())
    .toBe(404);
});

// --- 7. Accessibility, light and dark ---------------------------------------------------------------

for (const mode of ["light", "dark"] as const) {
  test(`axe is clean in ${mode} with the question open`, async ({ page, request }) => {
    await openIn(page, mode);
    const cv = await createExampleCv(request);
    const profile = await createProfileApi(request, cv.id);
    await openProfile(page, profile.id);
    await askToDelete(page, "profile");

    const results = await axeOf(page);
    expect(results.violations).toEqual([]);
  });

  test(`axe is clean in ${mode} with the notice of several long names at 320 px, and no sideways scroll`, async ({
    page,
    request,
  }) => {
    await openIn(page, mode);
    await page.setViewportSize({ width: 320, height: 800 });
    const cv = await createExampleCv(request);
    for (let i = 0; i < 3; i += 1) await createProfileApi(request, cv.id, longName("Wrapping"));
    await openCv(page, cv.id);
    await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));
    await expect(page.getByRole("region", { name: "This CV is in use" })).toBeFocused();

    expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0);
    const results = await axeOf(page);
    expect(results.violations).toEqual([]);
  });

  test(`axe is clean in ${mode} with the message after deleting`, async ({ page, request }) => {
    await openIn(page, mode);
    const cv = await createExampleCv(request);
    const profile = await createProfileApi(request, cv.id);
    // The other profile is the one that opens after deleting.
    await createProfileApi(request, cv.id);
    await openProfile(page, profile.id);
    await askToDelete(page, "profile").then((dialog) => confirmDelete(dialog, "profile"));
    await expect(page.getByText(`“${profile.name}” was deleted.`)).toBeVisible();

    const results = await axeOf(page);
    expect(results.violations).toEqual([]);
  });
}

// --- 8. Privacy: the name is in no address, title, console or storage; only this machine is called -

test("privacy: the name is in no address, tab title, console message or browser storage, after a refusal and after deleting", async ({
  page,
  request,
}) => {
  const cvName = privateName("Private CV");
  const profileName = privateName("Private profile");
  const cv = await createExampleCv(request, cvName);
  const profile = await createProfileApi(request, cv.id, profileName);

  const consoleTexts: string[] = [];
  const hosts = new Set<string>();
  const urls: string[] = [];
  page.on("console", (message) => consoleTexts.push(message.text()));
  page.on("pageerror", (error) => consoleTexts.push(error.message));
  page.on("request", (request) => {
    hosts.add(new URL(request.url()).hostname);
    urls.push(request.url());
  });

  const names = [cvName, profileName];
  const seen = async (label: string) => {
    const state = await page.evaluate(() =>
      JSON.stringify({
        local: { ...localStorage },
        session: { ...sessionStorage },
        cookies: document.cookie,
        title: document.title,
      }),
    );
    const everything = [page.url(), state, consoleTexts.join("\n"), urls.join("\n")];
    for (const name of names) {
      for (const text of everything) {
        expect(text, `${label}: ${name}`).not.toContain(name);
        expect(text, `${label}: ${name}`).not.toContain(encodeURIComponent(name));
      }
    }
  };

  await openCv(page, cv.id);
  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));
  await expect(page.getByRole("region", { name: "This CV is in use" })).toBeVisible();
  await seen("after a refusal");

  await openProfile(page, profile.id);
  await askToDelete(page, "profile").then((dialog) => confirmDelete(dialog, "profile"));
  await expect(page.getByText(`“${profileName}” was deleted.`)).toBeVisible();
  await seen("after deleting the profile");

  await openCv(page, cv.id);
  await askToDelete(page, "CV").then((dialog) => confirmDelete(dialog, "CV"));
  await expect(page.getByText(`“${cvName}” was deleted.`)).toBeVisible();
  await seen("after deleting the CV");

  for (const host of hosts) expect(LOCAL_HOSTS).toContain(host);
});
