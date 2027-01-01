// @vitest-environment jsdom
import { File as NodeFile } from "node:buffer";
import { onlineManager, useQuery } from "@tanstack/react-query";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ResumeImportSection } from "@/features/resumes/sections/resume-import-section";
import { ResumeSection } from "@/features/resumes/sections/resume-section";
import { apiClient } from "@/lib/api/client";
import { listResumesResumesGetOptions } from "@/lib/api/generated/@tanstack/react-query.gen";
import en from "../../locales/en.json" with { type: "json" };
import { deferred, json, requestsOf, routes, type Step, writesOf } from "./helpers/fetch-steps";
import { cleanup, renderWithProviders, stubBrowser } from "./helpers/render";
import { apiError, copyOf, SAMPLE_CONTENT, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

const READ = "GET /resumes/resume-1";
const REVISE = "POST /resumes/resume-1/revise";

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  onlineManager.setOnline(true);
});

const field = (label: string) => screen.getByLabelText(label) as HTMLInputElement;
const button = (name: string) => screen.getByRole("button", { name });
const isDisabled = (element: HTMLElement) =>
  element.hasAttribute("disabled") || element.getAttribute("aria-disabled") === "true";
const heading = () => screen.getByRole("heading", { level: 1 });
const savedCv = () => copyOf(SAMPLE_RESUME);

/** A saved CV that loads, with the answers of its other requests. */
function openSaved(extra: Record<string, Step | Step[]> = {}) {
  return routes({ [READ]: () => json(200, savedCv()), ...extra });
}

async function editName(value = "Renamed CV") {
  const name = await screen.findByLabelText("Name");
  fireEvent.change(name, { target: { value } });
}

const urlOf = (input: unknown) =>
  typeof input === "string" ? input : input instanceof URL ? input.href : (input as Request).url;

/** Keeps the query of the CVs page active, so a save has a list to refresh. */
function ListProbe() {
  useQuery(listResumesResumesGetOptions({ client: apiClient }));
  return null;
}

describe("loading a saved CV", () => {
  it.each([
    [
      "the CV does not exist",
      () => json(404, apiError("RESUME_NOT_FOUND")),
      en.ResumePage.notFoundTitle,
    ],
    [
      "the address has no CV id",
      () => json(422, apiError("INVALID_REQUEST", [{ field: "path.resume_id", message: "x" }])),
      en.ResumePage.notFoundTitle,
    ],
    [
      "the API does not answer",
      () => new TypeError("Failed to fetch"),
      en.CvsPage.errors.apiDown.title,
    ],
    [
      "the database does not answer",
      () => json(503, apiError("DATABASE_UNAVAILABLE")),
      en.CvsPage.errors.databaseDown.title,
    ],
    [
      "something else goes wrong",
      () => json(500, apiError("BOOM")),
      en.CvsPage.errors.unknownError.title,
    ],
  ])("shows the state when %s", async (_case, answer, text) => {
    routes({ [READ]: answer as Step });
    renderWithProviders(<ResumeSection id="resume-1" />);

    await screen.findByText(text);
  });

  it("shows the loading text while the CV is read", () => {
    routes({ [READ]: "never" });
    renderWithProviders(<ResumeSection id="resume-1" />);

    expect(screen.getByText(en.ResumePage.loading)).toBeTruthy();
    expect(heading().textContent).toBe(en.ResumePage.pendingTitle);
  });
});

describe("the contact details", () => {
  it("labels the known names and shows the others as they are, in order", async () => {
    const cv = savedCv();
    cv.content.contact = { phone: "1", Website: "example.test" };
    routes({ [READ]: () => json(200, cv) });
    renderWithProviders(<ResumeSection id="resume-1" />);

    const phone = await screen.findByLabelText("Phone");
    const website = screen.getByLabelText("Website");
    expect(phone.compareDocumentPosition(website) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("starts an empty form with the seven known details, empty and in order", () => {
    renderWithProviders(<ResumeImportSection />);
    fireEvent.click(button(en.ImportPage.startEmpty));

    const names = ["Title", "Email", "Phone", "LinkedIn", "Portfolio", "GitHub", "Location"];
    const boxes = names.map((name) => field(name));
    boxes.forEach((box, index) => {
      expect(box.value).toBe("");
      if (index > 0) {
        expect(
          boxes[index - 1].compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING,
        ).toBeTruthy();
      }
    });
  });

  it.each([
    ["a value and no name", "", "x", en.ResumeForm.errors.noName],
    ["a name that another detail has", "email", "x", en.ResumeForm.errors.repeatedName],
    ["a name with only digits", "2024", "x", en.ResumeForm.errors.digitsName],
  ])("sends nothing for %s", async (_case, name, value, message) => {
    const fetchMock = openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await screen.findByLabelText("Name");

    fireEvent.click(button(en.ResumeForm.contact.add));
    fireEvent.change(field("Contact detail 3: name"), { target: { value: name } });
    fireEvent.change(field("Contact detail 3: value"), { target: { value } });
    fireEvent.click(button(en.ResumeForm.bar.save));

    await screen.findByText(message);
    expect(writesOf(fetchMock)).toEqual([]);
  });
});

describe("saving", () => {
  it("sends one request when Save CV is pressed twice, and locks the fields", async () => {
    const answer = deferred();
    const fetchMock = openSaved({ [REVISE]: () => answer.response() });
    renderWithProviders(<ResumeSection id="resume-1" />);
    await editName();

    fireEvent.click(button(en.ResumeForm.bar.save));
    fireEvent.click(button(en.ResumeForm.bar.save));

    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(1));
    expect(writesOf(fetchMock)).toEqual([{ method: "POST", path: "/resumes/resume-1/revise" }]);
    expect(isDisabled(button(en.ResumeForm.bar.save))).toBe(true);
    expect(isDisabled(button(en.ResumeForm.bar.discard))).toBe(true);
    expect(field("Name").readOnly).toBe(true);
    answer.answer(json(200, { ...savedCv(), name: "Renamed CV", version: 2 }));
  });

  it("after saving says so, focuses the title and lists the CVs again", async () => {
    const fetchMock = openSaved({
      [REVISE]: () => json(200, { ...savedCv(), name: "Renamed CV", version: 2 }),
      "GET /resumes": () => json(200, []),
    });
    renderWithProviders(
      <>
        <ListProbe />
        <ResumeSection id="resume-1" />
      </>,
    );
    await editName();

    fireEvent.click(button(en.ResumeForm.bar.save));

    await screen.findByText(en.ResumeForm.saved);
    expect(document.activeElement).toBe(heading());
    expect(heading().textContent).toBe("Renamed CV");
    // The list is asked again after the save, so it shows the new name.
    await waitFor(() => {
      const sent = requestsOf(fetchMock).map(({ method, path }) => `${method} ${path}`);
      expect(sent.slice(sent.indexOf(REVISE) + 1)).toContain("GET /resumes");
    });
    expect(writesOf(fetchMock)).toEqual([{ method: "POST", path: "/resumes/resume-1/revise" }]);
  });

  it.each([
    ["no answer", () => new TypeError("Failed to fetch"), en.SaveNotice.noAnswer.heading],
    [
      "a timeout",
      () => new DOMException("timed out", "TimeoutError"),
      en.SaveNotice.noAnswer.heading,
    ],
    [
      "the database down",
      () => json(503, apiError("DATABASE_UNAVAILABLE")),
      en.SaveNotice.databaseDown.heading,
    ],
    [
      "a CV that is gone",
      () => json(404, apiError("RESUME_NOT_FOUND")),
      en.SaveNotice.gone.heading,
    ],
    ["another error", () => json(500, apiError("BOOM")), en.SaveNotice.unknown.heading],
  ])("keeps the text when saving fails with %s", async (_case, answer, text) => {
    openSaved({ [REVISE]: answer as Step });
    renderWithProviders(<ResumeSection id="resume-1" />);
    await editName("Typed name");

    fireEvent.click(button(en.ResumeForm.bar.save));

    await screen.findByText(text);
    expect(field("Name").value).toBe("Typed name");
  });
});

describe("focus after adding and removing", () => {
  it("moves the focus to the first field of an added section, and near a removed one", async () => {
    openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await screen.findByLabelText("Name");

    fireEvent.click(button(en.ResumeForm.textSections.add));
    expect(document.activeElement?.id).toBe("field-textSections-1-title");

    // Two sections now: removing the first leaves the new one, which takes its place.
    const main = document.querySelector("main") as HTMLElement;
    fireEvent.click(
      within(main).getAllByRole("button", { name: en.ResumeForm.textSections.remove })[0],
    );
    expect(document.activeElement?.textContent).toBe("Section 1");
  });

  it("names every field, and each Remove button is described by its item", async () => {
    openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await screen.findByLabelText("Name");

    for (const box of screen.getAllByRole("textbox") as HTMLInputElement[]) {
      expect(box.labels?.[0]?.textContent?.trim()).toBeTruthy();
    }
    for (const remove of screen.getAllByRole("button", { name: en.ResumeForm.jobs.remove })) {
      const described = document.getElementById(remove.getAttribute("aria-describedby") ?? "");
      expect(described?.textContent?.trim()).toBeTruthy();
    }
  });
});

describe("every part of the form", () => {
  const count = (label: RegExp | string) => screen.queryAllByLabelText(label).length;

  it("draws the Projects part and adds and removes a skill group, a project and a line", async () => {
    openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await screen.findByLabelText("Name");

    expect(screen.getByRole("heading", { name: en.ResumeForm.projects.heading })).toBeTruthy();
    expect(field(en.ResumeForm.projects.title).value).toBe("Sample project");

    fireEvent.click(button(en.ResumeForm.skills.add));
    expect(count(en.ResumeForm.skills.title)).toBe(2);
    fireEvent.click(
      screen.getAllByRole("button", { name: en.ResumeForm.skills.remove }).at(-1) as HTMLElement,
    );
    expect(count(en.ResumeForm.skills.title)).toBe(1);

    fireEvent.click(button(en.ResumeForm.projects.add));
    expect(count(en.ResumeForm.projects.title)).toBe(2);
    fireEvent.click(
      screen.getAllByRole("button", { name: en.ResumeForm.projects.remove }).at(-1) as HTMLElement,
    );
    expect(count(en.ResumeForm.projects.title)).toBe(1);

    const lines = () => count(/^Line \d+$/);
    const before = lines();
    fireEvent.click(
      screen.getAllByRole("button", { name: en.ResumeForm.lines.add }).at(-1) as HTMLElement,
    );
    expect(lines()).toBe(before + 1);
    fireEvent.click(screen.getAllByRole("button", { name: /^Remove line/ }).at(-1) as HTMLElement);
    expect(lines()).toBe(before);
  });

  it("saving twice keeps the ids the first save gave and repeats no item", async () => {
    const withNewJob = (id: string) => ({
      ...SAMPLE_CONTENT,
      roles: [
        ...SAMPLE_CONTENT.roles,
        {
          id,
          title: "New role",
          company: "New company",
          period: "2025",
          location: "Remote",
          bullets: [],
        },
      ],
    });
    const fetchMock = openSaved({
      [REVISE]: [
        () => json(200, { ...savedCv(), version: 2, content: withNewJob("r-new") }),
        () => json(200, { ...savedCv(), version: 3, content: withNewJob("r-new") }),
      ],
    });
    renderWithProviders(<ResumeSection id="resume-1" />);
    await screen.findByLabelText("Name");

    fireEvent.click(button(en.ResumeForm.jobs.add));
    fireEvent.change(screen.getAllByLabelText(en.ResumeForm.jobs.title).at(-1) as HTMLElement, {
      target: { value: "New role" },
    });
    fireEvent.change(screen.getAllByLabelText(en.ResumeForm.jobs.company).at(-1) as HTMLElement, {
      target: { value: "New company" },
    });
    fireEvent.click(button(en.ResumeForm.bar.save));
    await screen.findByText(en.ResumeForm.saved);

    await editName("Second save");
    fireEvent.click(button(en.ResumeForm.bar.save));
    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(2));

    const revises = fetchMock.mock.calls.filter(([input]) => urlOf(input).includes("/revise"));
    const bodies = await Promise.all(
      revises.map(
        async ([input, init]) =>
          JSON.parse(typeof init?.body === "string" ? init.body : await (input as Request).text())
            .content,
      ),
    );
    expect(bodies[1].roles.map((role: { id?: string }) => role.id)).toEqual(["r-1", "r-new"]);
    expect(bodies[1].roles).toHaveLength(2);
  });

  it("every Remove button has a name or description that tells it apart", async () => {
    openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await screen.findByLabelText("Name");

    const labels = screen.getAllByRole("button", { name: /^Remove/ }).map((remove) => {
      const described = document.getElementById(remove.getAttribute("aria-describedby") ?? "");
      return `${remove.getAttribute("aria-label") ?? remove.textContent} / ${described?.textContent?.trim() ?? ""}`;
    });
    expect(new Set(labels).size).toBe(labels.length);
  });
});

describe("discarding", () => {
  it("asks first, and Keep editing keeps the text and gives the focus back to Discard", async () => {
    openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await editName();

    fireEvent.click(button(en.ResumeForm.bar.discard));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText(en.DiscardDialog.discardTitle)).toBeTruthy();
    const keep = within(dialog).getByRole("button", { name: en.DiscardDialog.keep });
    // The dialog moves the focus a moment after it opens.
    await waitFor(() => expect(document.activeElement).toBe(keep));

    fireEvent.click(keep);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(field("Name").value).toBe("Renamed CV");
    expect(document.activeElement).toBe(button(en.ResumeForm.bar.discard));
  });

  it("the Escape key keeps editing too", async () => {
    openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await editName();

    fireEvent.click(button(en.ResumeForm.bar.discard));
    await screen.findByRole("alertdialog");
    fireEvent.keyDown(document.activeElement as Element, { key: "Escape" });

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(field("Name").value).toBe("Renamed CV");
  });

  it("Discard changes restores the saved values and hides the bar", async () => {
    openSaved();
    renderWithProviders(<ResumeSection id="resume-1" />);
    await editName();

    fireEvent.click(button(en.ResumeForm.bar.discard));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));

    await waitFor(() => expect(field("Name").value).toBe(SAMPLE_RESUME.name));
    expect(screen.queryByRole("button", { name: en.ResumeForm.bar.save })).toBeNull();
  });

  it("Discard changes on a new CV goes back to the file choice", async () => {
    renderWithProviders(<ResumeImportSection />);
    fireEvent.click(button(en.ImportPage.startEmpty));
    fireEvent.change(field("Name"), { target: { value: "Typed" } });

    fireEvent.click(button(en.ResumeForm.bar.discard));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));

    await screen.findByRole("button", { name: en.ImportPage.chooseFile });
    expect(heading().textContent).toBe(en.ImportPage.title);
  });
});

describe("offline", () => {
  it("saves and imports while the browser is offline", async () => {
    onlineManager.setOnline(false);
    const fetchMock = openSaved({
      [REVISE]: () => json(200, { ...savedCv(), version: 2 }),
      "POST /resumes/import-preview": () => json(200, savedCv().content),
    });
    const saving = renderWithProviders(<ResumeSection id="resume-1" />);
    await editName();
    fireEvent.click(button(en.ResumeForm.bar.save));
    await screen.findByText(en.ResumeForm.saved);
    saving.unmount();
    expect(writesOf(fetchMock)).toEqual([{ method: "POST", path: "/resumes/resume-1/revise" }]);

    renderWithProviders(<ResumeImportSection />);
    const file = new NodeFile(["# CV"], "cv.md", { type: "text/markdown" }) as unknown as File;
    fireEvent.change(document.querySelector('input[type="file"]') as HTMLInputElement, {
      target: { files: [file] },
    });

    await waitFor(() => expect(writesOf(fetchMock)).toHaveLength(2));
    expect(writesOf(fetchMock)[1]).toEqual({ method: "POST", path: "/resumes/import-preview" });
  });
});
