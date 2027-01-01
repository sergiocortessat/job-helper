import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { type APIRequestContext, expect, type Locator, type Page } from "@playwright/test";

// Shared by the end-to-end tests of the CV editor. Tests create fictional CVs only, in the
// database `job_helper_e2e`, with a random suffix in the name, and assert their own rows.
export const API_URL = "http://127.0.0.1:8100";
export const LOCAL_HOSTS = ["localhost", "127.0.0.1"];
export const EXAMPLE_CV = resolve(__dirname, "../../../backend/templates/master_cv.example.md");

/** The parts of a CV that the tests compare; the rest of the API content is left as it is. */
export type Content = {
  full_name: string;
  contact: Record<string, string>;
  sections: { id: string }[];
  projects: { id: string }[];
  roles: { id: string; company: string; bullets: { id: string }[] }[];
};
export type SavedCv = { id: string; name: string; version: number; content: Content };

export const uniqueName = (label: string) => `${label} ${randomUUID().slice(0, 8)}`;

/** The content the API reads from a Markdown file, without saving it. */
export async function previewOf(request: APIRequestContext, path = EXAMPLE_CV): Promise<Content> {
  const response = await request.post(`${API_URL}/resumes/import-preview`, {
    multipart: {
      file: { name: "cv.md", mimeType: "text/markdown", buffer: readFileSync(path) },
    },
  });
  expect(response.status()).toBe(200);
  return response.json();
}

/** A saved CV with the content of the example file, made through the API. */
export async function createExampleCv(request: APIRequestContext, name = uniqueName("Test CV")) {
  const content = await previewOf(request);
  const response = await request.post(`${API_URL}/resumes`, { data: { name, content } });
  expect(response.status()).toBe(201);
  return (await response.json()) as SavedCv;
}

export async function readCv(request: APIRequestContext, id: string): Promise<SavedCv> {
  const response = await request.get(`${API_URL}/resumes/${id}`);
  expect(response.status()).toBe(200);
  return response.json();
}

/** The names of all saved CVs in the API. */
export async function namesInApi(request: APIRequestContext): Promise<string[]> {
  const response = await request.get(`${API_URL}/resumes`);
  return ((await response.json()) as { name: string }[]).map((cv) => cv.name);
}

/** Opens the import page from the list, as a person does. */
export async function openImport(page: Page) {
  await page.goto("/cvs");
  await page.getByRole("link", { name: "Import CV", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Import a CV" })).toBeVisible();
  // The page is drawn before its scripts run. Until then a press or a chosen file does nothing.
  await page.waitForFunction(() => {
    const input = document.querySelector('input[type="file"]');
    return input !== null && Object.keys(input).some((key) => key.startsWith("__reactProps"));
  });
}

/** Imports the example file from the import page and waits for its form. */
export async function importExample(page: Page, path = EXAMPLE_CV) {
  await openImport(page);
  await page.locator('input[type="file"]').setInputFiles(path);
  await expect(page.getByRole("heading", { level: 1, name: "Review your CV" })).toBeVisible();
}

/** Presses "Save CV" and waits until the saved CV is on its page. Returns its id. */
export async function saveCv(page: Page): Promise<string> {
  await page.getByRole("button", { name: "Save CV" }).click();
  await expect(page.getByText("Your CV is saved.")).toBeVisible();
  await expect(page).toHaveURL(/\/cvs\/[0-9a-f-]{36}$/);
  return page.url().split("/").pop() as string;
}

/** Opens a saved CV from its page address and waits for its form. */
export async function openSaved(page: Page, id: string) {
  await page.goto(`/cvs/${id}`);
  await expect(page.getByLabel("Full name")).toBeVisible();
}

/** Every request that changes data, as "METHOD path", so a test can show what was sent. */
export function trackWrites(page: Page): string[] {
  const writes: string[] = [];
  page.on("request", (request) => {
    if (request.method() !== "GET")
      writes.push(`${request.method()} ${new URL(request.url()).pathname}`);
  });
  return writes;
}

/** Presses Tab until `target` has the focus. Fails after `limit` presses. */
export async function tabTo(page: Page, target: Locator, limit = 250) {
  for (let step = 0; step < limit; step += 1) {
    if (await target.evaluate((el) => el === document.activeElement)) return;
    await page.keyboard.press("Tab");
  }
  throw new Error(`focus did not reach the target after ${limit} Tab presses`);
}

/** Pixels that the page is wider than the window. Zero or less means no horizontal scroll. */
export function horizontalOverflow(page: Page): Promise<number> {
  return page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
}

export function axeOf(page: Page) {
  return new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
}

/** On the phone a part of the form is folded: opens it, and does nothing where it is not folded. */
export async function unfold(page: Page, part: RegExp) {
  const trigger = page.getByRole("button", { name: part });
  if ((await trigger.count()) === 0) return;
  if ((await trigger.getAttribute("aria-expanded")) !== "true") await trigger.click();
}
