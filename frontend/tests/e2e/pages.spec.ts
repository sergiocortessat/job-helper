import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import en from "../../locales/en.json" with { type: "json" };

const LOCAL_HOSTS = ["localhost", "127.0.0.1"];

test("fits 320 px, passes the WCAG 2.2 AA check and calls only this machine", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  await page.setViewportSize({ width: 320, height: 800 });

  for (const path of ["/", "/no-such-page"]) {
    await page.goto(path);
    if (path === "/") {
      await expect(page).toHaveURL(/\/cvs$/);
      // Measure the settled page, after the list has arrived.
      await expect(page.getByRole("status")).not.toContainText(en.CvsPage.loading);
    }
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, `horizontal scroll on ${path}`).toBeLessThanOrEqual(0);

    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(results.violations, `accessibility of ${path}`).toEqual([]);
  }

  for (const host of hosts) expect(LOCAL_HOSTS).toContain(host);
});
