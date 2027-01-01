import { expect, test } from "@playwright/test";
import {
  axeOf,
  createExampleCv,
  EXAMPLE_CV,
  horizontalOverflow,
  importExample,
  openImport,
  tabTo,
  unfold,
  uniqueName,
} from "./resume-helpers";

// The look of the CV editor: both colour schemes, the narrowest and widest windows, the
// keyboard, and what the bar and the menu cover. The pages use the real API.
const SCHEMES = ["light", "dark"] as const;
const WIDTHS = [320, 1280];

for (const colorScheme of SCHEMES) {
  for (const width of WIDTHS) {
    test(`${colorScheme} at ${width} px: import, form with errors and dialog are accessible and fit`, async ({
      page,
    }) => {
      await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
      await page.setViewportSize({ width, height: 800 });

      // The import page.
      await openImport(page);
      await expect(page.getByRole("button", { name: "Choose a file" })).toBeVisible();
      expect(await horizontalOverflow(page), "import page scrolls sideways").toBeLessThanOrEqual(0);
      expect((await axeOf(page)).violations).toEqual([]);

      // The form with errors: an empty form saved with nothing typed.
      await page.getByRole("button", { name: "Start with an empty form" }).click();
      await unfold(page, /^Name of this CV/);
      await page.getByLabel("Name", { exact: true }).fill(uniqueName("Look CV"));
      await page.getByRole("button", { name: "Save CV" }).click();
      await expect(page.getByRole("heading", { name: "1 field needs a change" })).toBeVisible();
      expect(
        await horizontalOverflow(page),
        "form with errors scrolls sideways",
      ).toBeLessThanOrEqual(0);
      expect((await axeOf(page)).violations).toEqual([]);

      // The dialog: something typed, then Discard.
      await unfold(page, /^Contact details/);
      await page.getByLabel("Full name").fill("Look Person");
      await page.getByRole("button", { name: "Discard", exact: true }).click();
      await expect(page.getByRole("alertdialog")).toBeVisible();
      expect(await horizontalOverflow(page), "dialog scrolls sideways").toBeLessThanOrEqual(0);
      expect((await axeOf(page)).violations).toEqual([]);
    });
  }
}

for (const colorScheme of SCHEMES) {
  test(`${colorScheme}: keyboard only at 320 px imports, edits and saves`, async ({ page }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    await page.setViewportSize({ width: 320, height: 800 });
    // Playwright catches the file window only from the first listener on. Added together with the
    // key press, it can be too late on a busy computer, and the browser cancels the window.
    page.on("filechooser", () => {});
    await openImport(page);

    // Enter on the button opens the file choice; the file is the example CV.
    await tabTo(page, page.getByRole("button", { name: "Choose a file" }));
    const [chooser] = await Promise.all([
      page.waitForEvent("filechooser"),
      page.keyboard.press("Enter"),
    ]);
    await chooser.setFiles(EXAMPLE_CV);
    await expect(page.getByRole("heading", { level: 1, name: "Review your CV" })).toBeVisible();

    // Edit the name by typing, then save with Enter on "Save CV".
    const name = uniqueName("Keyboard CV");
    // On the phone the name is folded: Enter on its button opens it.
    await tabTo(page, page.getByRole("button", { name: "Name of this CV" }));
    await page.keyboard.press("Enter");
    await tabTo(page, page.getByLabel("Name", { exact: true }));
    await page.keyboard.type(name);
    await tabTo(page, page.getByRole("button", { name: "Save CV" }));
    await page.keyboard.press("Enter");

    await expect(page.getByText("Your CV is saved.")).toBeVisible();
    await expect(page).toHaveURL(/\/cvs\/[0-9a-f-]{36}$/);
  });
}

test("a 100-character name and long words fit the form at 320 px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await importExample(page);
  const longWord = "Pneumonoultramicroscopicsilicovolcanoconiosis";
  const longName = "N".repeat(100);

  await unfold(page, /^Name of this CV/);
  await page.getByLabel("Name", { exact: true }).fill(longName);
  await unfold(page, /^Contact details/);
  await page.getByLabel("Full name").fill(`${longWord} ${longWord} ${longWord}`);
  await page.getByLabel("Email").fill(`${longWord}@example.test`);
  await unfold(page, /^Jobs/);
  await page.getByLabel("Job title", { exact: true }).first().fill(longWord.repeat(3));
  await page.getByLabel("Company", { exact: true }).first().fill(`${longWord} ${longWord}`);

  expect(
    await horizontalOverflow(page),
    "form with long text scrolls sideways",
  ).toBeLessThanOrEqual(0);
});

test("nothing focused is behind the bar or the menu at 320 px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await importExample(page);
  // Open every folded part, so each field is reachable with Tab.
  const parts = /^(Name of this CV|Contact details|Text sections|Skills|Jobs|Projects)/;
  for (const part of await page.getByRole("button", { name: parts }).all()) {
    if ((await part.getAttribute("aria-expanded")) !== "true") await part.click();
  }

  const covered: string[] = [];
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  for (let step = 0; step < 300; step += 1) {
    await page.keyboard.press("Tab");
    const result = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement | null;
      if (!active || active === document.body) return { done: true, hidden: "" };
      const bar = [...document.querySelectorAll("button")]
        .find((b) => b.textContent?.trim() === "Save CV")
        ?.closest(".fixed");
      const menu = document.querySelector("nav");
      if (active.closest(".fixed") === bar || active.closest("nav") === menu) {
        return { done: false, hidden: "" };
      }
      const box = active.getBoundingClientRect();
      const overlaps = (other: Element | null | undefined) => {
        if (!other) return false;
        const rect = other.getBoundingClientRect();
        return (
          box.bottom > rect.top &&
          box.top < rect.bottom &&
          box.right > rect.left &&
          box.left < rect.right
        );
      };
      const label = (
        active.textContent?.trim() ||
        active.getAttribute("aria-label") ||
        active.id
      ).slice(0, 60);
      return { done: false, hidden: overlaps(bar) || overlaps(menu) ? label : "" };
    });
    if (result.done) break;
    if (result.hidden) covered.push(`${step}: ${result.hidden}`);
  }
  expect(covered, "focused elements hidden behind the bar or the menu").toEqual([]);
});

test("buttons keep one size and the rows have an 18 px radius", async ({ page, request }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await openImport(page);
  const choose = page.getByRole("button", { name: "Choose a file" });
  const empty = page.getByRole("button", { name: "Start with an empty form" });
  const sizes = await Promise.all(
    [choose, empty].map((b) => b.evaluate((el) => el.getBoundingClientRect().height)),
  );
  for (const height of sizes) expect(height).toBeGreaterThanOrEqual(44);
  expect(sizes[0]).toBe(sizes[1]);
  expect(await choose.evaluate((el) => getComputedStyle(el).borderTopLeftRadius)).toBe("12px");

  const cv = await createExampleCv(request);
  await page.goto("/cvs");
  const row = page.locator("main li").filter({ hasText: cv.name }).getByRole("link");
  await row.hover();
  expect(await row.evaluate((el) => getComputedStyle(el).borderTopLeftRadius)).toBe("18px");
});
