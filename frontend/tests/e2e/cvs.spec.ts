import { randomUUID } from "node:crypto";
import { expect, type Page, type Route, test } from "@playwright/test";
import en from "../../locales/en.json" with { type: "json" };

// The end-to-end API on its own port and database. Tests create fictional CVs only, and
// assert their own rows, never a total, so they do not depend on each other or on the order.
const API_URL = "http://127.0.0.1:8100";
const LOCAL_HOSTS = ["localhost", "127.0.0.1"];

const fictionalCv = (name: string) => ({
  name,
  content: { full_name: "Test Person", contact: {}, sections: [], projects: [], roles: [] },
});

// The rows of the list. The menu has its own list items, so only those inside `main` count.
const rowsOf = (page: Page) => page.locator("main li");

async function createCv(
  request: import("@playwright/test").APIRequestContext,
  name = `Test CV ${randomUUID().slice(0, 8)}`,
): Promise<string> {
  const response = await request.post(`${API_URL}/resumes`, { data: fictionalCv(name) });
  expect(response.status()).toBe(201);
  return name;
}

/** Answers every list request with the given status and body, or holds it until released. */
async function answerList(page: Page, answer: (route: Route) => Promise<void> | void) {
  await page.route("**/resumes", answer);
}

const json = (status: number, body: unknown) => ({
  status,
  contentType: "application/json",
  body: JSON.stringify(body),
});

const cvRow = (name: string, day = "30") => ({
  id: randomUUID(),
  name,
  version: 1,
  updated_at: `2026-12-${day}T12:00:00Z`,
});

test("opens / and lists the saved CVs in the API order", async ({ page, request }) => {
  await createCv(request, `Alpha ${randomUUID().slice(0, 6)}`);
  await createCv(request, `Beta ${randomUUID().slice(0, 6)}`);
  const apiOrder = (await (await request.get(`${API_URL}/resumes`)).json()).map(
    (cv: { name: string }) => cv.name,
  );

  await page.goto("/");

  await expect(page).toHaveURL(/\/cvs$/);
  const rows = rowsOf(page);
  await expect(rows.first()).toBeVisible();
  const shown = await rows.allTextContents();
  expect(shown.length).toBe(apiOrder.length);
  shown.forEach((text, index) => {
    expect(text).toContain(apiOrder[index]);
  });
  // The title counts the rows on screen, in the plural or singular form.
  const count = shown.length;
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    count === 1 ? "1 saved CV" : `${count} saved CVs`,
  );
});

test("shows the date of the last change next to each name", async ({ page, request }) => {
  const name = await createCv(request);
  await page.goto("/cvs");

  const row = rowsOf(page).filter({ hasText: name });
  await expect(row).toContainText(/Updated \d{1,2} [A-Z][a-z]+ \d{4}/);
});

test("shows the empty state with no button", async ({ page }) => {
  await answerList(page, (route) => route.fulfill(json(200, [])));
  await page.goto("/cvs");

  await expect(page.getByRole("heading", { level: 1 })).toHaveText("No saved CVs yet");
  await expect(page.getByText(en.CvsPage.emptyTitle)).toBeVisible();
  // The header has the theme button, so only the content is checked.
  await expect(page.getByRole("main").getByRole("button")).toHaveCount(0);
});

test("shows loading with two placeholder bars until the list arrives", async ({ page }) => {
  let release: () => void = () => {};
  const released = new Promise<void>((resolve) => (release = resolve));
  await answerList(page, async (route) => {
    await released;
    await route.fulfill(json(200, [cvRow("Loaded CV")]));
  });
  await page.goto("/cvs");

  await expect(page.getByRole("status")).toContainText(en.CvsPage.loading);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(en.CvsPage.pendingTitle);
  release();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("1 saved CV");
});

test("says the API does not answer when the request fails", async ({ page }) => {
  await answerList(page, (route) => route.abort("failed"));
  await page.goto("/cvs");

  await expect(page.getByText(en.CvsPage.errors.apiDown.title)).toBeVisible();
  await expect(page.getByRole("button", { name: en.CvsPage.tryAgain })).toBeVisible();
});

test("gives up after 10 seconds with no answer", async ({ page }) => {
  test.setTimeout(30_000);
  // The route never answers, so the browser has to stop the request itself.
  await answerList(page, () => {});
  await page.goto("/cvs");

  await page.waitForTimeout(8_000);
  await expect(page.getByText(en.CvsPage.errors.apiDown.title)).toHaveCount(0);
  await expect(page.getByText(en.CvsPage.errors.apiDown.title)).toBeVisible({ timeout: 6_000 });
});

test("says the database does not answer", async ({ page }) => {
  await answerList(page, (route) =>
    route.fulfill(json(503, { error: { code: "DATABASE_UNAVAILABLE" } })),
  );
  await page.goto("/cvs");

  await expect(page.getByText(en.CvsPage.errors.databaseDown.title)).toBeVisible();
  await expect(page.getByRole("button", { name: en.CvsPage.tryAgain })).toBeVisible();
});

test("shows a generic error and not the response body", async ({ page }) => {
  const marker = `RAW-BODY-${randomUUID()}`;
  await answerList(page, (route) =>
    route.fulfill(json(500, { error: { code: "BOOM", detail: marker } })),
  );
  await page.goto("/cvs");

  await expect(page.getByText(en.CvsPage.errors.unknownError.title)).toBeVisible();
  await expect(page.getByText(en.CvsPage.errors.unknownError.text)).toBeVisible();
  await expect(page.locator("body")).not.toContainText(marker);
});

test("tries again with the keyboard: focus stays on the button, then moves to the title", async ({
  page,
}) => {
  let calls = 0;
  let release: () => void = () => {};
  const released = new Promise<void>((resolve) => (release = resolve));
  await answerList(page, async (route) => {
    calls += 1;
    if (calls === 1) return route.abort("failed");
    await released;
    await route.fulfill(json(200, [cvRow("Back CV")]));
  });
  await page.goto("/cvs");

  const retry = page.getByRole("button", { name: en.CvsPage.tryAgain });
  await expect(retry).toBeVisible();
  await retry.focus();
  await page.keyboard.press("Enter");

  await expect(page.getByRole("status")).toContainText(en.CvsPage.loading);
  await expect(retry).toBeFocused();
  release();

  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("1 saved CV");
});

test("keeps long names and names outside basic Latin inside their row at 320 px", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await answerList(page, (route) =>
    route.fulfill(json(200, [cvRow("A".repeat(100)), cvRow("Żółć Ąźćłń CV")])),
  );
  await page.goto("/cvs");

  await expect(rowsOf(page)).toHaveCount(2);
  await expect(page.getByText("Żółć Ąźćłń CV")).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});

test("keeps the last row and every focused element above the bottom menu at 320 px", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 640 });
  const rows = Array.from({ length: 30 }, (_, i) => cvRow(`Row ${String(i).padStart(2, "0")}`));
  await answerList(page, (route) => route.fulfill(json(200, rows)));
  await page.goto("/cvs");
  await expect(rowsOf(page)).toHaveCount(30);

  const last = rowsOf(page).last();
  await last.scrollIntoViewIfNeeded();
  const hidden = await page.evaluate(() => {
    const menu = document.querySelector("nav")?.getBoundingClientRect();
    const row = [...document.querySelectorAll("main li")].at(-1)?.getBoundingClientRect();
    return Boolean(menu && row && row.bottom > menu.top);
  });
  expect(hidden, "last row hidden behind the menu").toBe(false);

  // Walk every Tab stop and check that none is covered by the bottom menu.
  for (let step = 0; step < 6; step += 1) {
    await page.keyboard.press("Tab");
    const covered = await page.evaluate(() => {
      const active = document.activeElement;
      const menu = document.querySelector("nav")?.getBoundingClientRect();
      // The rows are not controls: after the menu link, Tab leaves the page, and the focus is on the body.
      if (!active || active === document.body || !menu) return false;
      if (document.querySelector("nav")?.contains(active)) return false;
      const box = active.getBoundingClientRect();
      return box.bottom > menu.top && box.top < menu.bottom;
    });
    expect(covered, `focused element ${step} hidden behind the menu`).toBe(false);
  }
});

test("calls only this machine", async ({ page, request }) => {
  await createCv(request);
  const hosts = new Set<string>();
  page.on("request", (req) => hosts.add(new URL(req.url()).hostname));

  await page.goto("/");
  await expect(rowsOf(page).first()).toBeVisible();

  for (const host of hosts) expect(LOCAL_HOSTS).toContain(host);
});

test("writes no CV name to cookies or browser storage", async ({ page, request, context }) => {
  const name = await createCv(request, `Storage ${randomUUID().slice(0, 8)}`);
  await page.goto("/cvs");
  await expect(rowsOf(page).filter({ hasText: name })).toBeVisible();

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
    return {
      local: JSON.stringify(localStorage),
      session: JSON.stringify(sessionStorage),
      idb,
    };
  });
  const cookies = (await context.cookies()).map((c) => `${c.name}=${c.value}`).join("\n");
  const everything = [stored.local, stored.session, ...stored.idb, cookies].join("\n");
  expect(everything).not.toContain(name);
});

test("writes no CV name or response body to the console", async ({ page, request }) => {
  const name = await createCv(request, `Console ${randomUUID().slice(0, 8)}`);
  const marker = `RAW-BODY-${randomUUID()}`;
  const messages: string[] = [];
  page.on("console", (message) => messages.push(message.text()));
  page.on("pageerror", (error) => messages.push(error.message));

  await page.goto("/cvs");
  await expect(rowsOf(page).filter({ hasText: name })).toBeVisible();
  await answerList(page, (route) =>
    route.fulfill(json(500, { error: { code: "BOOM", detail: marker } })),
  );
  await page.reload();
  await expect(page.getByText(en.CvsPage.errors.unknownError.title)).toBeVisible();

  const logged = messages.join("\n");
  expect(logged).not.toContain(name);
  expect(logged).not.toContain(marker);
});

const viewports = [
  ["phone", { width: 375, height: 700 }],
  ["desktop", { width: 1280, height: 800 }],
] as const;

for (const [label, viewport] of viewports) {
  test(`${label}: buttons and menu links are 44 px high, buttons have 12 px corners`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await answerList(page, (route) => route.fulfill(json(500, { error: { code: "BOOM" } })));
    await page.goto("/cvs");
    await expect(page.getByRole("button", { name: en.CvsPage.tryAgain })).toBeVisible();

    const controls = await page.evaluate(() =>
      [...document.querySelectorAll("button, nav a")].map((el) => ({
        label: (el.textContent ?? "").trim(),
        tag: el.tagName,
        height: el.getBoundingClientRect().height,
        radius: getComputedStyle(el).borderTopLeftRadius,
      })),
    );
    expect(controls.length).toBeGreaterThan(0);
    for (const control of controls) {
      expect(control.height, `${control.tag} "${control.label}" height`).toBeGreaterThanOrEqual(44);
      if (control.tag === "BUTTON") {
        expect(control.radius, `button "${control.label}" radius`).toBe("12px");
      }
    }
  });
}

test("the viewport has viewport-fit=cover and the bottom menu sits on the safe area", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await answerList(page, (route) => route.fulfill(json(200, [])));
  await page.goto("/cvs");

  await expect(page.locator('meta[name="viewport"]').first()).toHaveAttribute(
    "content",
    /viewport-fit=cover/,
  );
  // The strip at the bottom of a phone with no home button.
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Emulation.setSafeAreaInsetsOverride", { insets: { bottom: 34 } });

  const menu = page.locator("nav").first();
  await expect(menu).toBeVisible();
  const box = await menu.evaluate((el) => ({
    position: getComputedStyle(el).position,
    bottom: el.getBoundingClientRect().bottom,
    viewportHeight: window.innerHeight,
    // calc(0.375rem + env(safe-area-inset-bottom)): 6 px and the inset of 34 px.
    paddingBottom: getComputedStyle(el).paddingBottom,
  }));
  expect(box.position).toBe("fixed");
  expect(box.bottom).toBeCloseTo(box.viewportHeight, 0);
  expect(box.paddingBottom).toBe("40px");
});
