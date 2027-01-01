import { expect, type Page, test } from "@playwright/test";
import { API_URL, axeOf, horizontalOverflow, openImport, unfold } from "./resume-helpers";

// The theme switch in the browser: no flash on reload, the choice, the keyboard, unsaved text,
// and the menu at 320 px and on desktop. The list of CVs is answered by route, so no database is used.
// The colours are those of docs/DESIGN.md.
const DARK_BACKGROUND = "rgb(18, 18, 22)";
const LIGHT_BACKGROUND = "rgb(244, 244, 242)";
const LIST = [
  {
    id: "00000000-0000-4000-8000-000000000001",
    name: "Theme CV",
    version: 1,
    updated_at: "2026-12-30T12:00:00Z",
  },
];

const themeButton = (page: Page) => page.getByRole("button", { name: /^Theme:/ });
const option = (page: Page, name: string) => page.getByRole("menuitemradio", { name, exact: true });

async function serveList(page: Page) {
  await page.route("**/resumes", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(LIST) }),
  );
}

async function backgroundOf(page: Page) {
  return page.evaluate(() => getComputedStyle(document.body).backgroundColor);
}

async function focusedText(page: Page) {
  return page.evaluate(() => document.activeElement?.textContent?.trim() ?? "");
}

test("no flash on reload in both directions, with the script only", async ({ page }) => {
  await serveList(page);
  // Each case: the stored choice, the system setting, and the colour the page must have.
  const cases: [string, "light" | "dark", string][] = [
    ["dark", "light", DARK_BACKGROUND],
    ["light", "dark", LIGHT_BACKGROUND],
  ];
  for (const [stored, system, expected] of cases) {
    await page.emulateMedia({ colorScheme: system, reducedMotion: "reduce" });
    await page.goto("/cvs");
    await page.evaluate((value) => localStorage.setItem("theme", value), stored);

    // React never runs: only the inline script in the head can give the stored colours.
    const aborted: string[] = [];
    const recordAbort = (request: { url: () => string }) => aborted.push(request.url());
    page.on("requestfailed", recordAbort);
    await page.route(/\/_next\/static\/.*\.js/, (route) => route.abort());
    await page.reload({ waitUntil: "domcontentloaded" });
    await expect.poll(() => aborted.length).toBeGreaterThan(0);
    page.off("requestfailed", recordAbort);

    expect(await backgroundOf(page), `stored ${stored}, system ${system}`).toBe(expected);
    // The divider under the header follows the chosen theme, against the opposite system setting.
    const divider = await page.evaluate(
      () => getComputedStyle(document.querySelector("header") as Element).borderBottomWidth,
    );
    expect(divider, `header divider, stored ${stored}, system ${system}`).toBe(
      stored === "dark" ? "1px" : "0px",
    );
    await page.unroute(/\/_next\/static\/.*\.js/);
  }
});

test("System follows the system setting live; a chosen theme does not; the choice survives a reload", async ({
  page,
}) => {
  await serveList(page);
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await page.goto("/cvs");
  await expect(themeButton(page)).toHaveAccessibleName("Theme: System");

  // System follows the system setting, also while the page is open.
  await expect.poll(() => backgroundOf(page)).toBe(LIGHT_BACKGROUND);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect.poll(() => backgroundOf(page)).toBe(DARK_BACKGROUND);
  await page.emulateMedia({ colorScheme: "light" });
  await expect.poll(() => backgroundOf(page)).toBe(LIGHT_BACKGROUND);

  // Light keeps light when the system turns dark.
  await themeButton(page).click();
  await option(page, "Light").click();
  await expect(themeButton(page)).toHaveAccessibleName("Theme: Light");
  await page.emulateMedia({ colorScheme: "dark" });
  await expect.poll(() => backgroundOf(page)).toBe(LIGHT_BACKGROUND);

  // The choice is kept after a reload, and the button says so. The reload logs no page error and no hydration error.
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error" && /hydrat/i.test(message.text())) problems.push(message.text());
  });
  await page.reload();
  await expect(themeButton(page)).toHaveAccessibleName("Theme: Light");
  await expect.poll(() => backgroundOf(page)).toBe(LIGHT_BACKGROUND);
  expect(await page.evaluate(() => localStorage.getItem("theme"))).toBe("light");
  expect(problems, "page errors and hydration errors after the reload").toEqual([]);

  // The button is 44 x 44. The chosen row is heavier and has its own background.
  const box = await themeButton(page).boundingBox();
  expect(box?.width, "button width").toBe(44);
  expect(box?.height, "button height").toBe(44);
  await themeButton(page).click();
  const rowStyle = (name: string) =>
    option(page, name).evaluate((element) => {
      const style = getComputedStyle(element);
      return { weight: Number(style.fontWeight), background: style.backgroundColor };
    });
  const chosen = await rowStyle("Light");
  for (const other of ["System", "Dark"]) {
    const style = await rowStyle(other);
    expect(chosen.weight, `Light is heavier than ${other}`).toBeGreaterThan(style.weight);
    expect(chosen.background, `Light has another background than ${other}`).not.toBe(
      style.background,
    );
  }
  await page.keyboard.press("Escape");
  await expect(option(page, "Light")).toBeHidden();
});

test("keyboard: open, arrows, Enter choose, Escape closes, and the focus goes back to the button", async ({
  page,
}) => {
  await serveList(page);
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await page.goto("/cvs");

  // Open with Enter, move with the arrow keys to Dark, choose with Enter.
  await themeButton(page).focus();
  await page.keyboard.press("Enter");
  await expect(option(page, "Dark")).toBeVisible();
  await expect
    .poll(async () => {
      if ((await focusedText(page)) === "Dark") return "Dark";
      await page.keyboard.press("ArrowDown");
      return focusedText(page);
    })
    .toBe("Dark");
  await page.keyboard.press("Enter");
  await expect(option(page, "Dark")).toBeHidden();
  await expect(themeButton(page)).toBeFocused();
  await expect(themeButton(page)).toHaveAccessibleName("Theme: Dark");
  await expect.poll(() => backgroundOf(page)).toBe(DARK_BACKGROUND);

  // Open again and press Escape: nothing changes and the focus is back on the button.
  await page.keyboard.press("Enter");
  await expect(option(page, "System")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(option(page, "System")).toBeHidden();
  await expect(themeButton(page)).toBeFocused();
  await expect(themeButton(page)).toHaveAccessibleName("Theme: Dark");
});

test("unsaved CV text stays in the form after a choice, and no request goes to the API", async ({
  page,
}) => {
  await serveList(page);
  await page.emulateMedia({ colorScheme: "light", reducedMotion: "reduce" });
  await openImport(page);
  await page.getByRole("button", { name: "Start with an empty form" }).click();
  await unfold(page, /^Name of this CV/);
  const name = page.getByLabel("Name", { exact: true });
  await name.fill("Unsaved draft");

  const apiRequests: string[] = [];
  page.on("request", (request) => {
    if (request.url().startsWith(API_URL)) apiRequests.push(request.url());
  });
  await themeButton(page).click();
  await option(page, "Dark").click();
  await expect(themeButton(page)).toHaveAccessibleName("Theme: Dark");

  await expect(name).toHaveValue("Unsaved draft");
  expect(apiRequests, "requests to the API after the choice").toEqual([]);
});

test("at 320 px and on desktop, in light and dark: the open menu fits, no sideways scroll, and it is accessible", async ({
  page,
}) => {
  await serveList(page);
  for (const colorScheme of ["light", "dark"] as const) {
    for (const width of [320, 1280]) {
      await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
      await page.setViewportSize({ width, height: 800 });
      await page.goto("/cvs");
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

      await themeButton(page).click();
      const menu = option(page, "System");
      await expect(menu).toBeVisible();

      expect(
        await horizontalOverflow(page),
        `sideways scroll at ${width} ${colorScheme}`,
      ).toBeLessThanOrEqual(0);
      const box = await page.getByRole("menu").boundingBox();
      expect(box, "menu box").not.toBeNull();
      expect(box?.x ?? -1, `menu left edge at ${width}`).toBeGreaterThanOrEqual(0);
      expect((box?.x ?? 0) + (box?.width ?? 0), `menu right edge at ${width}`).toBeLessThanOrEqual(
        width,
      );

      const results = await axeOf(page);
      expect(
        results.violations,
        `accessibility at ${width} px in ${colorScheme} with the menu open`,
      ).toEqual([]);

      await page.keyboard.press("Escape");
      await expect(menu).toBeHidden();
    }
  }
});
