// @vitest-environment jsdom
import { File as NodeFile } from "node:buffer";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ResumeImportSection } from "@/features/resumes/sections/resume-import-section";
import en from "../../locales/en.json" with { type: "json" };
import { json, requestsOf, serve, writesOf } from "./helpers/fetch-steps";
import { cleanup, renderWithProviders, stubBrowser } from "./helpers/render";
import { apiError, SAMPLE_CONTENT } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const fileInput = () => document.querySelector<HTMLInputElement>('input[type="file"]');
/**
 * The file of the browser. jsdom's File cannot go into a request, so Node's is used.
 */
const fileNamed = (name: string) =>
  new NodeFile(["# CV"], name, { type: "text/markdown" }) as unknown as File;
const chooseFile = (name: string) => {
  fireEvent.change(fileInput() as HTMLInputElement, { target: { files: [fileNamed(name)] } });
};
const button = (name: string) => screen.getByRole("button", { name });
const isDisabled = (element: HTMLElement) =>
  element.hasAttribute("disabled") || element.getAttribute("aria-disabled") === "true";

describe("import: reasons a file cannot be read", () => {
  it.each([
    ["tooLarge", "big.md", "it is larger than 1 MB"],
    ["notUtf8", "latin.md", "it is not a UTF-8 text file"],
    ["sameId", "twins.md", "two items have the same id"],
    ["noContent", "empty.md", "no sections, projects or jobs were found"],
  ])("explains %s and names the file %s", async (reason, name, message) => {
    serve(() => json(422, apiError("INVALID_RESUME_FILE", [{ field: "body.file", message }])));
    renderWithProviders(<ResumeImportSection />);

    chooseFile(name);

    await screen.findByText(en.ImportPage.failures[reason as keyof typeof en.ImportPage.failures]);
    expect(screen.getByText(`Choose a different file. You chose ${name}.`)).toBeTruthy();
  });

  it("explains a file that is not .md and sends no request", async () => {
    const fetchMock = serve(() => json(200, {}));
    renderWithProviders(<ResumeImportSection />);

    chooseFile("notes.txt");

    await screen.findByText(en.ImportPage.failures.notMarkdown);
    expect(screen.getByText(`Choose a different file. You chose notes.txt.`)).toBeTruthy();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("explains that the API does not answer and asks to choose the file again", async () => {
    serve(new TypeError("Failed to fetch"));
    renderWithProviders(<ResumeImportSection />);

    chooseFile("cv.md");

    await screen.findByText(en.ImportPage.failures.apiDown);
    expect(screen.getByText("Choose the file again. You chose cv.md.")).toBeTruthy();
  });

  it("explains any other reason with the generic text", async () => {
    serve(() => json(500, apiError("BOOM")));
    renderWithProviders(<ResumeImportSection />);

    chooseFile("cv.md");

    await screen.findByText(en.ImportPage.failures.other);
  });
});

/** Dispatches the browser's question before the page is left. True when it is asked. */
function browserAsks() {
  const event = new Event("beforeunload", { cancelable: true });
  window.dispatchEvent(event);
  return event.defaultPrevented;
}

describe("leaving the import form", () => {
  it("asks before the page is left for a form read from a file", async () => {
    serve(() => json(200, SAMPLE_CONTENT));
    renderWithProviders(<ResumeImportSection />);

    chooseFile("cv.md");

    await screen.findByText(en.ImportPage.reviewTitle);
    expect(browserAsks()).toBe(true);
  });

  it("does not ask for an untouched empty form", () => {
    renderWithProviders(<ResumeImportSection />);

    fireEvent.click(button(en.ImportPage.startEmpty));

    expect(browserAsks()).toBe(false);
  });
});

describe("a CV that is not saved yet", () => {
  it("has no delete button, read from a file or started empty", async () => {
    serve(() => json(200, SAMPLE_CONTENT));
    const page = renderWithProviders(<ResumeImportSection />);
    chooseFile("cv.md");
    await screen.findByText(en.ImportPage.reviewTitle);
    expect(screen.queryByRole("button", { name: en.ResumeDelete.button })).toBeNull();
    page.unmount();

    renderWithProviders(<ResumeImportSection />);
    fireEvent.click(button(en.ImportPage.startEmpty));
    await screen.findByLabelText("Full name");
    expect(screen.queryByRole("button", { name: en.ResumeDelete.button })).toBeNull();
  });
});

describe("import: reading", () => {
  it("reads the same file again after a failure", async () => {
    const fetchMock = serve(
      () => json(422, apiError("INVALID_RESUME_FILE", [{ field: "body.file", message: "x" }])),
      () => json(422, apiError("INVALID_RESUME_FILE", [{ field: "body.file", message: "x" }])),
    );
    renderWithProviders(<ResumeImportSection />);

    const file = fileNamed("cv.md");
    fireEvent.change(fileInput() as HTMLInputElement, { target: { files: [file] } });
    await screen.findByText(en.ImportPage.failures.other);
    fireEvent.change(fileInput() as HTMLInputElement, { target: { files: [file] } });

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(writesOf(fetchMock)).toEqual([
      { method: "POST", path: "/resumes/import-preview" },
      { method: "POST", path: "/resumes/import-preview" },
    ]);
  });

  it("disables both buttons while the file is read", async () => {
    serve("never");
    renderWithProviders(<ResumeImportSection />);

    chooseFile("cv.md");

    await screen.findByText(en.ImportPage.reading);
    expect(isDisabled(button(en.ImportPage.chooseFile))).toBe(true);
    expect(isDisabled(button(en.ImportPage.startEmpty))).toBe(true);
  });

  it("shows the form with no file button once the empty form starts", () => {
    renderWithProviders(<ResumeImportSection />);

    fireEvent.click(button(en.ImportPage.startEmpty));

    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(en.ImportPage.newTitle);
    expect(screen.queryByRole("button", { name: en.ImportPage.chooseFile })).toBeNull();
    expect(fileInput()).toBeNull();
  });

  it("sends the file only to the preview, which saves nothing", async () => {
    const fetchMock = serve(() =>
      json(200, { name: "", fullName: "", contact: {}, sections: [], projects: [], roles: [] }),
    );
    renderWithProviders(<ResumeImportSection />);

    chooseFile("cv.md");

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(requestsOf(fetchMock)).toEqual([{ method: "POST", path: "/resumes/import-preview" }]);
  });
});
