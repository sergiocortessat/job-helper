import { type APIRequestContext, expect, type Page, test } from "@playwright/test";
import { createExampleCv, namesInApi, openSaved, readCv } from "./resume-helpers";

// A saved CV with one change that is not saved. The menu link "CVs" leads away from it.
async function editedCv(page: Page, request: APIRequestContext) {
  const cv = await createExampleCv(request);
  await openSaved(page, cv.id);
  await page.getByLabel("Full name").fill("Changed Person");
  return cv;
}

const leaveDialog = (page: Page) =>
  page.getByRole("alertdialog", { name: "Leave without saving?" });

test("a menu link asks, and keep editing keeps the text", async ({ page, request }) => {
  const cv = await editedCv(page, request);

  await page.getByRole("link", { name: "CVs", exact: true }).click();

  await expect(leaveDialog(page)).toBeVisible();
  await leaveDialog(page).getByRole("button", { name: "Keep editing" }).click();
  await expect(leaveDialog(page)).toHaveCount(0);
  await expect(page).toHaveURL(new RegExp(`/cvs/${cv.id}$`));
  await expect(page.getByLabel("Full name")).toHaveValue("Changed Person");
});

test("discard changes goes to the link and keeps the saved text", async ({ page, request }) => {
  const cv = await editedCv(page, request);
  const savedName = cv.content.full_name;

  await page.getByRole("link", { name: "CVs", exact: true }).click();
  await leaveDialog(page).getByRole("button", { name: "Discard changes" }).click();

  await expect(page).toHaveURL(/\/cvs$/);
  await expect(page.locator("main li").filter({ hasText: cv.name })).toBeVisible();
  expect((await readCv(request, cv.id)).content.full_name).toBe(savedName);
});

test("the back button asks", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  await page.goto("/cvs");
  await page.locator("main li").filter({ hasText: cv.name }).getByRole("link").click();
  await expect(page).toHaveURL(new RegExp(`/cvs/${cv.id}$`));
  await page.getByLabel("Full name").fill("Changed by back");

  // The browser does not finish the going back while the page asks, so do not wait for it.
  await page.evaluate(() => history.back());

  await expect(leaveDialog(page)).toBeVisible();
  await expect(page).toHaveURL(new RegExp(`/cvs/${cv.id}$`));
  await leaveDialog(page).getByRole("button", { name: "Keep editing" }).click();
  await expect(page.getByLabel("Full name")).toHaveValue("Changed by back");
});

test("discard changes after the back button goes back", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  await page.goto("/cvs");
  await page.locator("main li").filter({ hasText: cv.name }).getByRole("link").click();
  await expect(page).toHaveURL(new RegExp(`/cvs/${cv.id}$`));
  await page.getByLabel("Full name").fill("Changed by back");

  await page.evaluate(() => history.back());
  await leaveDialog(page).getByRole("button", { name: "Discard changes" }).click();

  // The back button's own target is the list, and the typed text is gone.
  await expect(page).toHaveURL(/\/cvs$/);
  expect((await readCv(request, cv.id)).content.full_name).not.toBe("Changed by back");
});

test("a reload asks, and staying keeps the text", async ({ page, request }) => {
  const cv = await editedCv(page, request);
  // Playwright dismisses the browser's question unless a listener answers it: dismiss = stay.
  const asked = new Promise<string>((resolve) =>
    page.once("dialog", (dialog) => {
      resolve(dialog.type());
      void dialog.dismiss();
    }),
  );

  // The reload waits for the answer, so do not wait for the reload itself.
  await page.evaluate(() => location.reload()).catch(() => undefined);

  expect(await asked).toBe("beforeunload");
  await expect(page).toHaveURL(new RegExp(`/cvs/${cv.id}$`));
  await expect(page.getByLabel("Full name")).toHaveValue("Changed Person");
});

test("no question after saving or with no change", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  await openSaved(page, cv.id);
  let questions = 0;
  page.on("dialog", (dialog) => {
    questions += 1;
    void dialog.dismiss();
  });

  // No change: a menu link goes straight away.
  await page.getByRole("link", { name: "CVs", exact: true }).click();
  await expect(page).toHaveURL(/\/cvs$/);

  // A change, then a save: the link goes straight away too.
  await page.locator("main li").filter({ hasText: cv.name }).getByRole("link").click();
  await page.getByLabel("Full name").fill("Saved Person");
  await page.getByRole("button", { name: "Save CV" }).click();
  await expect(page.getByText("Your CV is saved.")).toBeVisible();
  await page.getByRole("link", { name: "CVs", exact: true }).click();

  await expect(page).toHaveURL(/\/cvs$/);
  await expect(leaveDialog(page)).toHaveCount(0);
  expect(questions).toBe(0);
  expect((await readCv(request, cv.id)).content.full_name).toBe("Saved Person");
  expect(await namesInApi(request)).toContain(cv.name);
});
