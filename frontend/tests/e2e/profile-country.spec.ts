import { type APIRequestContext, expect, type Page, test } from "@playwright/test";
import {
  chooseCv,
  chooseWorkCountry,
  createProfileApi,
  openNewProfile,
  openParts,
  openProfile,
  readProfile,
  waitForFormDrawn,
} from "./profile-helpers";
import { API_URL, axeOf, createExampleCv, tabTo, uniqueName } from "./resume-helpers";

// The optional country of a profile, with the real API. Each test makes its own CV and profile.

const workCountry = (page: Page) => page.getByRole("combobox", { name: "You work from" });
const removeButton = (page: Page, country: string) =>
  page.getByRole("button", { name: `Remove ${country}` });

/** The country the API holds for a profile, polled until a save has reached it. */
async function expectCountryInApi(request: APIRequestContext, id: string, country: string | null) {
  await expect
    .poll(async () => (await readProfile(request, id)).work_country, { timeout: 15_000 })
    .toBe(country);
}

test("creates without a country, adds one, removes it, saves and reloads with it empty", async ({
  page,
  request,
}) => {
  const cv = await createExampleCv(request);
  await openNewProfile(page);
  await page.getByLabel("Profile name").fill(uniqueName("No country profile"));
  await chooseCv(page, cv.name);
  await page.getByLabel("Job title", { exact: true }).first().fill("Data engineer");
  await expect(workCountry(page)).toContainText("Choose a country");
  await expect(removeButton(page, "Spain")).toHaveCount(0);

  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page).toHaveURL(/\/profiles\/[0-9a-f-]{36}$/);
  const id = page.url().split("/").pop() as string;
  await expectCountryInApi(request, id, null);

  await chooseWorkCountry(page, "Spain");
  await expect(removeButton(page, "Spain")).toBeVisible();
  await page.getByRole("button", { name: "Save profile" }).click();
  await expectCountryInApi(request, id, "ES");

  await removeButton(page, "Spain").click();
  await expect(workCountry(page)).toContainText("Choose a country");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expectCountryInApi(request, id, null);

  await page.reload();
  await waitForFormDrawn(page);
  await openParts(page);
  await expect(workCountry(page)).toContainText("Choose a country");
  await expect(removeButton(page, "Spain")).toHaveCount(0);
});

test("keyboard only at 320 px removes the country, and the empty profile is saved", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  const cv = await createExampleCv(request);
  const profile = await createProfileApi(request, cv.id);
  await openProfile(page, profile.id);

  await tabTo(page, removeButton(page, "Spain"));
  await page.keyboard.press("Enter");

  await expect(removeButton(page, "Spain")).toHaveCount(0);
  await expect(workCountry(page)).toBeFocused();
  await expect(page.getByRole("listbox")).toHaveCount(0);

  await tabTo(page, page.getByRole("button", { name: "Save profile" }));
  await page.keyboard.press("Enter");

  await expectCountryInApi(request, profile.id, null);
});

test("the remove button is 44 by 44 on the phone, and a long country name does not run under it", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  const cv = await createExampleCv(request);
  const created = await request.post(`${API_URL}/search-profiles`, {
    data: {
      name: uniqueName("Long country profile"),
      resume_id: cv.id,
      work_country: "GS",
      job_titles: [{ title: "Data engineer", synonyms: [] }],
      search_areas: { worldwide: false, regions: ["europe"], countries: [] },
    },
  });
  expect(created.status()).toBe(201);
  const { id } = (await created.json()) as { id: string };
  await openProfile(page, id);

  const button = removeButton(page, "South Georgia & South Sandwich Islands");
  await expect(button).toBeVisible();
  const box = await button.boundingBox();
  expect(box?.width).toBeGreaterThanOrEqual(44);
  expect(box?.height).toBeGreaterThanOrEqual(44);

  const textRight = await workCountry(page).evaluate((trigger) => {
    const walker = document.createTreeWalker(trigger, NodeFilter.SHOW_TEXT);
    let right = 0;
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.textContent?.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const rect of range.getClientRects()) right = Math.max(right, rect.right);
    }
    return right;
  });
  expect(textRight).toBeLessThanOrEqual((box?.x ?? 0) + 0.5);
});

for (const colorScheme of ["light", "dark"] as const) {
  test(`${colorScheme}: the country with its remove button shown is accessible`, async ({
    page,
    request,
  }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    const cv = await createExampleCv(request);
    const profile = await createProfileApi(request, cv.id);
    await openProfile(page, profile.id);
    await expect(removeButton(page, "Spain")).toBeVisible();

    expect((await axeOf(page)).violations).toEqual([]);
  });
}
