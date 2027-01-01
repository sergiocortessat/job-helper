import { expect, type Page, test } from "@playwright/test";
import { createProfileApi, openNewProfile, openParts, openProfile } from "./profile-helpers";
import { axeOf, createExampleCv, horizontalOverflow } from "./resume-helpers";

// The look of the profiles: both colour schemes, the narrowest and widest windows, the list, the
// form with errors, an open country list and the question. The pages use the real API.
const SCHEMES = ["light", "dark"] as const;
const WIDTHS = [320, 1280];

/** Tab through the form at 320 px and name what is focused but covered by the bar or the menu. */
async function coveredFocus(page: Page): Promise<string[]> {
  await openParts(page);
  const covered: string[] = [];
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  for (let step = 0; step < 300; step += 1) {
    await page.keyboard.press("Tab");
    const result = await page.evaluate(() => {
      const active = document.activeElement as HTMLElement | null;
      if (!active || active === document.body) return { done: true, hidden: "" };
      const bar = [...document.querySelectorAll("button")]
        .find((b) => b.textContent?.trim() === "Save profile")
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
  return covered;
}

for (const colorScheme of SCHEMES) {
  test(`${colorScheme} at 320 and 1280 px: list, form with errors, open list and question are accessible and fit`, async ({
    page,
    request,
  }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    const cv = await createExampleCv(request);
    const profile = await createProfileApi(request, cv.id);

    for (const width of WIDTHS) {
      await page.setViewportSize({ width, height: 800 });

      // The list of profiles, with its tabs.
      await page.goto("/profiles");
      await expect(page.getByRole("link", { name: profile.name, exact: true })).toBeVisible();
      // The list moves to the first profile, and the title comes with that page.
      await expect(page).toHaveTitle(/ - job-helper$/);
      expect(
        await horizontalOverflow(page),
        `list scrolls sideways at ${width}`,
      ).toBeLessThanOrEqual(0);
      expect((await axeOf(page)).violations).toEqual([]);

      // The form with errors: a new profile saved with nothing typed.
      await openNewProfile(page);
      await page.getByRole("button", { name: "Save profile" }).click();
      await expect(page.getByRole("heading", { name: /fields? need a change/ })).toBeVisible();
      expect(
        await horizontalOverflow(page),
        `form scrolls sideways at ${width}`,
      ).toBeLessThanOrEqual(0);
      expect((await axeOf(page)).violations).toEqual([]);

      // An open country list.
      await openProfile(page, profile.id);
      await page.getByRole("combobox", { name: "You work from" }).click();
      await expect(page.getByRole("listbox")).toBeVisible();
      expect(
        await horizontalOverflow(page),
        `open list scrolls sideways at ${width}`,
      ).toBeLessThanOrEqual(0);
      expect((await axeOf(page)).violations).toEqual([]);
      await page.keyboard.press("Escape");

      // The question: something typed, then Discard.
      await page.getByLabel("In your words").fill("Look text");
      await page.getByRole("button", { name: "Discard", exact: true }).click();
      await expect(page.getByRole("alertdialog")).toBeVisible();
      expect(
        await horizontalOverflow(page),
        `question scrolls sideways at ${width}`,
      ).toBeLessThanOrEqual(0);
      expect((await axeOf(page)).violations).toEqual([]);
      await page.getByRole("alertdialog").getByRole("button", { name: "Keep editing" }).click();

      if (width === 320) {
        expect(
          await coveredFocus(page),
          "focused elements hidden behind the bar or the menu",
        ).toEqual([]);
      }
    }
  });
}
