import { mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, join } from "node:path";
import { expect, test } from "@playwright/test";
import {
  createExampleCv,
  EXAMPLE_CV,
  importExample,
  LOCAL_HOSTS,
  namesInApi,
  openImport,
  openSaved,
  previewOf,
  readCv,
  saveCv,
  trackWrites,
  uniqueName,
} from "./resume-helpers";

test("imports the example CV, saves it and lists it", async ({ page, request }) => {
  const name = uniqueName("Import CV");
  const preview = await previewOf(request);
  await importExample(page);
  const writes = trackWrites(page);

  // The form shows the file's values before anything is saved.
  await expect(page.getByLabel("Full name")).toHaveValue(preview.full_name);
  await expect(page.getByLabel("Name", { exact: true })).toHaveValue("");
  expect(writes).toEqual([]);

  await page.getByLabel("Name", { exact: true }).fill(name);
  const id = await saveCv(page);

  // The saved content is the file's content, with the same ids and order.
  const saved = await readCv(request, id);
  expect(saved.name).toBe(name);
  expect(saved.content).toEqual(preview);

  await page.goto("/cvs");
  await expect(page.locator("main li").filter({ hasText: name })).toBeVisible();
});

test("saves an empty form without empty contact details", async ({ page, request }) => {
  const name = uniqueName("Empty CV");
  await openImport(page);
  await page.getByRole("button", { name: "Start with an empty form" }).click();

  await page.getByLabel("Name", { exact: true }).fill(name);
  await page.getByLabel("Full name").fill("Test Person");
  await page.getByLabel("Email").fill("test.person@example.com");
  const id = await saveCv(page);

  const saved = await readCv(request, id);
  expect(saved.content.contact).toEqual({ email: "test.person@example.com" });
});

test("says why notes.md cannot be read", async ({ page }) => {
  const folder = join(tmpdir(), `job-helper-e2e-${process.pid}`);
  mkdirSync(folder, { recursive: true });
  // Bytes that are not UTF-8 text, under a name that ends in .md.
  const broken = join(folder, "notes.md");
  writeFileSync(broken, Buffer.from([0xff, 0xfe, 0xfa, 0x00]));

  await openImport(page);
  await page.locator('input[type="file"]').setInputFiles(broken);

  const status = page.getByRole("status");
  await expect(status).toContainText("This file is not UTF-8 text.");
  await expect(status).toContainText("You chose notes.md.");
  await expect(page.getByRole("heading", { name: "Review your CV" })).toHaveCount(0);

  // Choosing a file that is not Markdown explains that too.
  const text = join(folder, "notes.txt");
  writeFileSync(text, "Not a CV");
  await page.locator('input[type="file"]').setInputFiles(text);
  await expect(status).toContainText("This is not a .md file.");
  await expect(status).toContainText("You chose notes.txt.");
});

test("edits a saved CV and keeps ids and order", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  const before = (await readCv(request, cv.id)).content;

  await page.goto("/cvs");
  await page.locator("main li").filter({ hasText: cv.name }).getByRole("link").click();
  await expect(page.getByLabel("Full name")).toHaveValue(before.full_name as string);

  // A text, a new job, and one line removed from the first job.
  await page.getByLabel("Company", { exact: true }).first().fill("Changed Company");
  await page.getByRole("button", { name: "Add a job" }).click();
  await page.getByLabel("Job title", { exact: true }).last().fill("New role");
  await page.getByLabel("Company", { exact: true }).last().fill("New company");
  await page.getByRole("button", { name: "Remove line 1" }).first().click();
  const id = await saveCv(page);

  await page.reload();
  await expect(page.getByLabel("Company", { exact: true }).first()).toHaveValue("Changed Company");

  const after = (await readCv(request, id)).content;
  const old = before;
  expect(after.roles[0].company).toBe("Changed Company");
  expect(after.roles[0].bullets).toHaveLength(old.roles[0].bullets.length - 1);
  // Items that stay keep their ids and their order. The new job goes at the end.
  expect(after.roles.slice(0, old.roles.length).map((r: { id: string }) => r.id)).toEqual(
    old.roles.map((r: { id: string }) => r.id),
  );
  expect(after.roles.length).toBe(old.roles.length + 1);
  expect(after.projects).toEqual(old.projects);
  expect(after.sections).toEqual(old.sections);
  expect(after.contact).toEqual(old.contact);
  expect(after.full_name).toBe(old.full_name);
});

test("saving twice keeps the ids of the first save", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  await openSaved(page, cv.id);
  const first = (await readCv(request, cv.id)).content;

  await page.getByLabel("Full name").fill("Second Save");
  await saveCv(page);
  const second = (await readCv(request, cv.id)).content;

  expect(second.full_name).toBe("Second Save");
  expect(second.sections).toEqual(first.sections);
  expect(second.roles).toEqual(first.roles);
});

test("shows each error next to its field and saves nothing", async ({ page, request }) => {
  const name = uniqueName("Errors CV");
  await importExample(page);
  await page.getByLabel("Name", { exact: true }).fill(name);
  await page.getByLabel("Full name").fill("");
  await page.getByLabel("Job title", { exact: true }).first().fill("");
  await page.getByRole("button", { name: "Save CV" }).click();

  const notice = page.locator("section[tabindex='-1']");
  await expect(notice.getByRole("heading", { name: "2 fields need a change" })).toBeVisible();
  await expect(notice.getByRole("link", { name: "Full name" })).toBeVisible();
  await expect(notice.getByRole("link", { name: "Job 1: job title" })).toBeVisible();
  await expect(page.getByText("Write your full name.")).toBeVisible();
  await expect(page.getByText("Write a job title.")).toBeVisible();
  await expect(notice).toBeFocused();
  expect(await namesInApi(request)).not.toContain(name);
});

test("says another CV has this name", async ({ page, request }) => {
  const taken = await createExampleCv(request);
  await importExample(page);
  await page.getByLabel("Name", { exact: true }).fill(taken.name);
  await page.getByRole("button", { name: "Save CV" }).click();

  await expect(page.getByText("Another CV has this name. Choose a different one.")).toBeVisible();
  await expect(
    page.locator("section[tabindex='-1']").getByRole("link", { name: "Name" }),
  ).toBeVisible();
  // Still one CV with that name: the second one was not saved.
  const names = await namesInApi(request);
  expect(names.filter((n) => n === taken.name)).toHaveLength(1);
});

test("no error stays hidden at 375 px", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await importExample(page);
  // On the phone the name is folded too: open it, then type.
  await page.getByRole("button", { name: "Name of this CV" }).click();
  await page.getByLabel("Name", { exact: true }).fill(uniqueName("Phone CV"));

  // Empty a job title inside the folded part of the jobs, then fold the part again.
  const jobs = page.getByRole("button", { name: /^Jobs/ });
  await jobs.click();
  await page.getByLabel("Job title", { exact: true }).first().fill("");
  await jobs.click();
  await expect(page.getByLabel("Job title", { exact: true }).first()).toBeHidden();

  await page.getByRole("button", { name: "Save CV" }).click();
  // The part with the error has opened by itself.
  await expect(page.getByLabel("Job title", { exact: true }).first()).toBeVisible();

  // Fold it again, then the link brings the part and the focus back.
  await jobs.click();
  await expect(page.getByLabel("Job title", { exact: true }).first()).toBeHidden();
  await page
    .locator("section[tabindex='-1']")
    .getByRole("link", { name: "Job 1: job title" })
    .click();
  await expect(page.getByLabel("Job title", { exact: true }).first()).toBeVisible();
  await expect(page.getByLabel("Job title", { exact: true }).first()).toBeFocused();
});

test("does not overwrite a CV changed in another tab", async ({ browser, request }) => {
  const cv = await createExampleCv(request);
  const context = await browser.newContext();
  const first = await context.newPage();
  const second = await context.newPage();
  await openSaved(first, cv.id);
  await openSaved(second, cv.id);

  await first.getByLabel("Full name").fill("First Tab");
  await saveCv(first);

  await second.getByLabel("Full name").fill("Second Tab");
  await second.getByRole("button", { name: "Save CV" }).click();
  await expect(second.getByText("This CV changed somewhere else")).toBeVisible();
  // Nothing overwritten: the API has the first change, and the second tab keeps its text.
  expect((await readCv(request, cv.id)).content.full_name).toBe("First Tab");
  await expect(second.getByLabel("Full name")).toHaveValue("Second Tab");

  await second.getByRole("button", { name: "Load the saved version" }).click();
  await expect(second.getByText("This CV changed somewhere else")).toHaveCount(0);
  await expect(second.getByLabel("Full name")).toHaveValue("First Tab");
  await context.close();
});

test("discard asks before losing the changes", async ({ page, request }) => {
  const cv = await createExampleCv(request);
  await openSaved(page, cv.id);
  const savedName = (await readCv(request, cv.id)).content.full_name;

  await page.getByLabel("Full name").fill("Typed Not Saved");
  await page.getByRole("button", { name: "Discard", exact: true }).click();
  const dialog = page.getByRole("alertdialog");
  await expect(dialog.getByText("Discard your changes?")).toBeVisible();

  await dialog.getByRole("button", { name: "Keep editing" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByLabel("Full name")).toHaveValue("Typed Not Saved");
  await expect(page.getByRole("button", { name: "Discard", exact: true })).toBeFocused();

  await page.getByRole("button", { name: "Discard", exact: true }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Discard changes" }).click();
  await expect(page.getByLabel("Full name")).toHaveValue(savedName);
  await expect(page.getByRole("button", { name: "Save CV" })).toHaveCount(0);
});

test("a CV that does not exist says so", async ({ page }) => {
  for (const address of ["/cvs/00000000-0000-4000-8000-000000000000", "/cvs/not-an-id"]) {
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("This CV does not exist");
    await expect(page.getByRole("link", { name: "Go to your CVs" })).toBeVisible();
  }
});

test("leaves no CV text in storage, addresses, titles or console and calls only this machine", async ({
  page,
  request,
  context,
}) => {
  const name = uniqueName("Storage CV");
  // Listened to from before the import, so the sending of the file is watched too.
  const messages: string[] = [];
  page.on("console", (message) => messages.push(message.text()));
  page.on("pageerror", (error) => messages.push(error.message));
  const hosts = new Set<string>();
  page.on("request", (req) => hosts.add(new URL(req.url()).hostname));
  const preview = await previewOf(request);
  await importExample(page);
  await page.getByLabel("Name", { exact: true }).fill(name);
  const id = await saveCv(page);
  await page.reload();
  await expect(page.getByLabel("Full name")).toHaveValue(preview.full_name);

  // The address holds the id only, and the tab title no CV text.
  expect(new URL(page.url()).pathname).toBe(`/cvs/${id}`);
  expect(await page.title()).not.toContain(name);
  expect(await page.title()).not.toContain(preview.full_name);

  // Every field asks the browser not to remember it.
  const autocomplete = await page
    .locator("input, textarea")
    .evaluateAll((fields) => fields.map((f) => f.getAttribute("autocomplete")));
  expect(autocomplete.length).toBeGreaterThan(0);
  for (const value of autocomplete) expect(value).toBe("off");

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
    return [JSON.stringify(localStorage), JSON.stringify(sessionStorage), ...idb].join("\n");
  });
  const cookies = (await context.cookies()).map((c) => `${c.name}=${c.value}`).join("\n");
  // The name of the file is a secret too: it names the person's file.
  const secrets = [name, preview.full_name, basename(EXAMPLE_CV)];
  for (const text of [stored, cookies, page.url(), await page.title(), messages.join("\n")]) {
    for (const secret of secrets) expect(text).not.toContain(secret);
  }
  for (const host of hosts) expect(LOCAL_HOSTS).toContain(host);
});

test("the same file chosen twice is read again", async ({ page }) => {
  const folder = join(tmpdir(), `job-helper-e2e-${process.pid}`);
  mkdirSync(folder, { recursive: true });
  const broken = join(folder, "same-file.md");
  writeFileSync(broken, Buffer.from([0xff, 0xfe, 0xfa, 0x00]));

  await openImport(page);
  const writes = trackWrites(page);
  const input = page.locator('input[type="file"]');
  await input.setInputFiles(broken);
  await expect(page.getByRole("status")).toContainText("This file is not UTF-8 text.");

  // The same file again, in the real input: the browser must send it once more.
  await input.setInputFiles(broken);
  await expect(page.getByRole("status")).toContainText("You chose same-file.md.");
  await expect.poll(() => writes.length).toBe(2);
  expect(writes).toEqual(["POST /resumes/import-preview", "POST /resumes/import-preview"]);
});
