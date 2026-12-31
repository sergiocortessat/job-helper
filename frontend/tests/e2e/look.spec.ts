import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

// The look of docs/DESIGN.md, checked in the browser: both colour schemes, three widths,
// reduced motion and the fonts. The pages are answered by route, so they do not touch the database.
const LOCAL_HOSTS = ["localhost", "127.0.0.1"];
const WIDTHS = [1280, 390, 320];
const SCHEMES = ["light", "dark"] as const;

const LIST = [
  {
    id: "00000000-0000-4000-8000-000000000001",
    name: "Look CV",
    version: 1,
    updated_at: "2026-12-30T12:00:00Z",
  },
];

async function serveList(page: Page, body: unknown[] = LIST) {
  await page.route("**/resumes", (route) =>
    route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(body) }),
  );
}

async function axeOf(page: Page) {
  return new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
}

for (const colorScheme of SCHEMES) {
  for (const width of WIDTHS) {
    test(`${colorScheme} at ${width} px: accessible and no horizontal scroll on every page`, async ({
      page,
    }) => {
      await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
      await page.setViewportSize({ width, height: 800 });

      // [path, rows the list API answers with]: the list, the empty list, and the page not found.
      const cases: [string, unknown[]][] = [
        ["/cvs", LIST],
        ["/cvs", []],
        ["/no-such-page", LIST],
      ];
      for (const [path, rows] of cases) {
        await serveList(page, rows);
        await page.goto(path);
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
        await page.waitForLoadState("networkidle");

        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        );
        expect(overflow, `horizontal scroll on ${path} at ${width}`).toBeLessThanOrEqual(0);
        const results = await axeOf(page);
        expect(
          results.violations,
          `accessibility of ${path} at ${width} in ${colorScheme}`,
        ).toEqual([]);
      }
    });
  }
}

test("the error state is accessible and fits at 320 px in dark", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 320, height: 800 });
  await page.route("**/resumes", (route) => route.abort("failed"));
  await page.goto("/cvs");

  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
  expect((await axeOf(page)).violations).toEqual([]);
});

test("the page follows the system setting for light and dark", async ({ page }) => {
  await serveList(page);
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/cvs");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const darkBackground = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(darkBackground).toBe("rgb(18, 18, 22)");

  await page.emulateMedia({ colorScheme: "light" });
  const lightBackground = await page.evaluate(
    () => getComputedStyle(document.body).backgroundColor,
  );
  expect(lightBackground).toBe("rgb(244, 244, 242)");
});

test("every control shows a 3 px focus outline and nothing moves with reduced motion", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
  await page.route("**/resumes", (route) => route.abort("failed"));
  await page.goto("/cvs");
  const retry = page.getByRole("button", { name: "Try again" });
  await expect(retry).toBeVisible();

  await page.keyboard.press("Tab");
  const outline = await page.evaluate(() => {
    const style = getComputedStyle(document.activeElement as Element);
    return { width: style.outlineWidth, style: style.outlineStyle, offset: style.outlineOffset };
  });
  expect(outline).toEqual({ width: "3px", style: "solid", offset: "3px" });

  const duration = await retry.evaluate((element) => getComputedStyle(element).transitionDuration);
  expect(duration).toBe("0s");
});

test("uses Space Grotesk and Inter from this machine only", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  await serveList(page);
  await page.goto("/cvs");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  const families = await page.evaluate(() => ({
    heading: getComputedStyle(document.querySelector("h1") as Element).fontFamily,
    body: getComputedStyle(document.body).fontFamily,
  }));
  expect(families.heading).toMatch(/Space[_ ]Grotesk/i);
  expect(families.body).toMatch(/Inter/i);
  for (const host of hosts) expect(LOCAL_HOSTS).toContain(host);
});

test("the page not found shows the header, the title and the home link", async ({ page }) => {
  await page.goto("/no-such-page");

  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Page not found");
  await expect(page.getByRole("navigation", { name: "Main menu" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Go to the home page" })).toBeVisible();
});
