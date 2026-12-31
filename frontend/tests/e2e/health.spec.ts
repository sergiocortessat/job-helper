import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import en from "../../locales/en.json" with { type: "json" };

const LOCAL_HOSTS = ["localhost", "127.0.0.1"];

test("the home page says that the API and its database answer", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("status")).toHaveText(en.Health.working);
});

test("the home page says that the API does not answer when the request is aborted", async ({
  page,
}) => {
  await page.route("**/health", (route) => route.abort());
  await page.goto("/");

  await expect(page.getByRole("status")).toHaveText(en.Health.apiDown);
});

test("fits 320 px, passes the WCAG 2.2 AA check and calls only this machine", async ({ page }) => {
  const hosts = new Set<string>();
  page.on("request", (request) => hosts.add(new URL(request.url()).hostname));
  await page.setViewportSize({ width: 320, height: 800 });

  for (const path of ["/", "/no-such-page"]) {
    await page.goto(path);
    if (path === "/") {
      // Measure the settled page: the button changes colour while a check starts or ends.
      await expect(page.getByRole("status")).not.toHaveText(en.Health.loading);
      await page.addStyleTag({
        content: "*, *::before, *::after { transition: none !important; }",
      });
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
