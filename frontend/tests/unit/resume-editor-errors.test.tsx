// @vitest-environment jsdom
import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ResumeImportSection } from "@/features/resumes/sections/resume-import-section";
import { ResumeSection } from "@/features/resumes/sections/resume-section";
import en from "../../locales/en.json" with { type: "json" };
import { deferred, json, requestsOf, routes, type Step } from "./helpers/fetch-steps";
import { router } from "./helpers/navigation-mock";
import { cleanup, renderWithProviders, stubBrowser } from "./helpers/render";
import { apiError, copyOf, SAMPLE_RESUME } from "./helpers/resume-fixtures";

vi.mock("@/lib/i18n/navigation", () => import("./helpers/navigation-mock"));
vi.mock("next/navigation", () => import("./helpers/navigation-mock"));

const READ = "GET /resumes/resume-1";
const REVISE = "POST /resumes/resume-1/revise";
const CREATE = "POST /resumes";

beforeEach(() => stubBrowser(true));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  onlineManager.setOnline(true);
});

const field = (label: string) => screen.getByLabelText(label) as HTMLInputElement;
const button = (name: string) => screen.getByRole("button", { name });
const savedCv = () => copyOf(SAMPLE_RESUME);
const notice = () =>
  screen.getByRole("region", { name: /need a change|could not be saved|changed somewhere/ });

/** The API rejects the name and the title of the first job, as the form sent them. */
const rejected = (...fields: string[]) =>
  json(
    422,
    apiError(
      "INVALID_REQUEST",
      fields.map((field) => ({ field, message: "x" })),
    ),
  );

async function openEdited(answer: Step) {
  routes({ [READ]: () => json(200, savedCv()), [REVISE]: answer });
  renderWithProviders(<ResumeSection id="resume-1" />);
  const name = await screen.findByLabelText("Name");
  fireEvent.change(name, { target: { value: "" } });
  const job = field("Job title");
  fireEvent.change(job, { target: { value: "" } });
  fireEvent.click(button(en.ResumeForm.bar.save));
}

/** Saves a CV whose API answer rejects these fields, as sent. */
async function openRejected(...fields: string[]) {
  routes({ [READ]: () => json(200, savedCv()), [REVISE]: () => rejected(...fields) });
  renderWithProviders(<ResumeSection id="resume-1" />);
  fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Renamed CV" } });
  fireEvent.click(button(en.ResumeForm.bar.save));
  await screen.findByText(/fields need a change/);
}

describe("the notice after a rejected save", () => {
  it("links each rejected field, puts the text next to it, and takes the focus", async () => {
    await openEdited(() => rejected("body.name", "body.content.roles.0.title"));

    await screen.findByText("2 fields need a change");
    expect(document.activeElement).toBe(notice());
    expect(within(notice()).getByRole("link", { name: "Name" }).getAttribute("href")).toBe(
      "#field-name",
    );
    expect(screen.getByText("Write a name.")).toBeTruthy();
    expect(screen.getByText("Write a job title.")).toBeTruthy();
  });

  it("a link moves the focus to its field", async () => {
    await openEdited(() => rejected("body.content.roles.0.title"));

    fireEvent.click(await screen.findByRole("link", { name: "Job 1: job title" }));

    expect(document.activeElement?.id).toBe("field-roles-0-title");
  });

  it("says nothing was saved when only a problem with no field is left", async () => {
    await openEdited(() => rejected("body.content.unknown"));

    await screen.findByText(en.SaveNotice.otherOnly.heading);
    expect(screen.getByText(en.SaveNotice.other)).toBeTruthy();
    expect(within(notice()).queryByRole("link")).toBeNull();
  });
});

describe("the links of the notice", () => {
  it("names each kind of field as the form does, in the order on screen", async () => {
    // Sent in another order than the screen: the notice must still follow the screen.
    const sent = [
      "body.content.projects.0.bullets.0.text",
      "body.content.roles.0.bullets.0.text",
      "body.content.projects.0.title",
      "body.content.roles.0.company",
      "body.content.sections.1.title",
      "body.content.contact.email",
      "body.content.sections.0.text",
      "body.content.sections.0.title",
      "body.content.full_name",
      "body.name",
    ];
    await openRejected(...sent);

    const links = within(notice())
      .getAllByRole("link")
      .map((link) => link.textContent);
    expect(links).toEqual([
      "Name",
      "Full name",
      "Email",
      "Section 1: section title",
      "Section 1: text",
      "Skill group 1: group",
      "Job 1: company",
      "Job 1: line 1",
      "Project 1: title",
      "Project 1: line 1",
    ]);
  });
});

describe("the phone", () => {
  it("opens every part with an error, so no error stays hidden", async () => {
    stubBrowser(false);
    await openEdited(() => rejected("body.name", "body.content.roles.0.title"));

    await screen.findByText("2 fields need a change");
    expect(within(notice()).getAllByRole("link")).toHaveLength(2);
    expect(document.getElementById("field-name")).not.toBeNull();
    expect(document.getElementById("field-roles-0-title")).not.toBeNull();
    // Open, not only mounted: a closed part keeps its fields in the page, hidden.
    expect(document.getElementById("field-name")?.closest("[hidden]")).toBeNull();
    expect(document.getElementById("field-roles-0-title")?.closest("[hidden]")).toBeNull();
  });

  it("a link opens a closed part and focuses its field", async () => {
    stubBrowser(false);
    await openEdited(() => rejected("body.content.roles.0.title"));
    await screen.findByRole("link", { name: "Job 1: job title" });

    // Fold the jobs part again: its panel is hidden, then the link opens it.
    fireEvent.click(screen.getByRole("button", { name: /Jobs/ }));
    await waitFor(() =>
      expect(document.getElementById("field-roles-0-title")?.closest("[hidden]")).not.toBeNull(),
    );
    fireEvent.click(screen.getByRole("link", { name: "Job 1: job title" }));

    await waitFor(() => expect(document.activeElement?.id).toBe("field-roles-0-title"));
    expect(document.getElementById("field-roles-0-title")?.closest("[hidden]")).toBeNull();
  });
});

describe("a CV that changed somewhere else", () => {
  it("says so, overwrites nothing and keeps the text", async () => {
    await openEdited(() => json(409, apiError("RESUME_CHANGED")));

    await screen.findByText(en.SaveNotice.changed.heading);
    expect(field("Name").value).toBe("");
    expect(button(en.SaveNotice.changed.load)).toBeTruthy();
  });

  it("loading the saved version replaces the form", async () => {
    const newer = { ...savedCv(), name: "Saved on another tab" };
    routes({
      [READ]: [() => json(200, savedCv()), () => json(200, newer)],
      [REVISE]: () => json(409, apiError("RESUME_CHANGED")),
    });
    renderWithProviders(<ResumeSection id="resume-1" />);
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Mine" } });
    fireEvent.click(button(en.ResumeForm.bar.save));
    fireEvent.click(await screen.findByRole("button", { name: en.SaveNotice.changed.load }));

    await waitFor(() => expect(field("Name").value).toBe("Saved on another tab"));
    expect(screen.queryByText(en.SaveNotice.changed.heading)).toBeNull();
  });

  it("keeps the text when the saved version cannot be loaded", async () => {
    routes({
      [READ]: [() => json(200, savedCv()), new TypeError("Failed to fetch")],
      [REVISE]: () => json(409, apiError("RESUME_CHANGED")),
    });
    renderWithProviders(<ResumeSection id="resume-1" />);
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Mine" } });
    fireEvent.click(button(en.ResumeForm.bar.save));
    fireEvent.click(await screen.findByRole("button", { name: en.SaveNotice.changed.load }));

    await screen.findByText(en.SaveNotice.changed.loadFailed);
    expect(field("Name").value).toBe("Mine");
  });
});

describe("Discard changes after the notice that the CV changed", () => {
  it("loads the saved version", async () => {
    const newer = { ...savedCv(), name: "Saved on another tab" };
    routes({
      [READ]: [() => json(200, savedCv()), () => json(200, newer)],
      [REVISE]: () => json(409, apiError("RESUME_CHANGED")),
    });
    renderWithProviders(<ResumeSection id="resume-1" />);
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Mine" } });
    fireEvent.click(button(en.ResumeForm.bar.save));
    await screen.findByText(en.SaveNotice.changed.heading);

    fireEvent.click(button(en.ResumeForm.bar.discard));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));

    await waitFor(() => expect(field("Name").value).toBe("Saved on another tab"));
    expect(screen.queryByText(en.SaveNotice.changed.heading)).toBeNull();
    await waitFor(() =>
      expect(document.activeElement).toBe(screen.getByRole("heading", { level: 1 })),
    );
  });

  it("keeps the text and says so when the saved version cannot be loaded", async () => {
    routes({
      [READ]: [() => json(200, savedCv()), new TypeError("Failed to fetch")],
      [REVISE]: () => json(409, apiError("RESUME_CHANGED")),
    });
    renderWithProviders(<ResumeSection id="resume-1" />);
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Mine" } });
    fireEvent.click(button(en.ResumeForm.bar.save));
    await screen.findByText(en.SaveNotice.changed.heading);

    fireEvent.click(button(en.ResumeForm.bar.discard));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));

    const failed = await screen.findByText(en.SaveNotice.changed.loadFailed);
    expect(field("Name").value).toBe("Mine");
    await waitFor(() =>
      expect(document.activeElement).toBe(failed.closest("section[tabindex='-1']")),
    );
  });
});

describe("a save that got no answer", () => {
  it("advises to check the list in another tab before saving a new CV again", async () => {
    routes({ "POST /resumes": new TypeError("Failed to fetch") });
    renderWithProviders(<ResumeImportSection />);
    fireEvent.click(button(en.ImportPage.startEmpty));
    fireEvent.change(field("Name"), { target: { value: "New CV" } });
    fireEvent.change(field("Full name"), { target: { value: "Ana Example" } });
    fireEvent.click(button(en.ResumeForm.bar.save));

    await screen.findByText(en.SaveNotice.noAnswer.heading);
    const text = document.querySelector("section[tabindex='-1']")?.textContent ?? "";
    expect(text).toContain(en.SaveNotice.noAnswer.newCv);
  });
});

describe("a refetch of the CV", () => {
  it("does not replace the typed text, and reopening the page loads again", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const page = () => (
      <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
        <QueryClientProvider client={client}>
          <ResumeSection id="resume-1" />
        </QueryClientProvider>
      </NextIntlClientProvider>
    );
    const fetchMock = routes({
      [READ]: [
        () => json(200, savedCv()),
        () => json(200, { ...savedCv(), name: "Server name", updated_at: "2026-12-31T08:00:00Z" }),
      ],
    });
    const first = render(page());
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Typed" } });

    await client.invalidateQueries();
    await waitFor(() => expect(requestsOf(fetchMock)).toHaveLength(2));
    expect(field("Name").value).toBe("Typed");

    first.unmount();
    await new Promise((resolve) => setTimeout(resolve, 20));
    render(page());
    await waitFor(() => expect(requestsOf(fetchMock)).toHaveLength(3));
    expect(await screen.findByDisplayValue("Server name")).toBeTruthy();
  });
});

describe("leaving during a save", () => {
  it("does not go on to the saved page when the save ends after leaving", async () => {
    const answer = deferred();
    routes({ [READ]: () => json(200, savedCv()), [REVISE]: () => answer.response() });
    renderWithProviders(<ResumeSection id="resume-1" />);
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Mine" } });
    fireEvent.click(button(en.ResumeForm.bar.save));

    fireEvent.click(screen.getByRole("link", { name: "CVs" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText(en.DiscardDialog.savingText)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));
    answer.answer(json(200, { ...savedCv(), name: "Mine", version: 2 }));

    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/cvs"));
    expect(screen.queryByText(en.ResumeForm.saved)).toBeNull();
  });

  it("does not open the new CV's page when it is created after leaving", async () => {
    const answer = deferred();
    routes({ [CREATE]: () => answer.response() });
    renderWithProviders(<ResumeImportSection />);
    fireEvent.click(button(en.ImportPage.startEmpty));
    fireEvent.change(field("Name"), { target: { value: "New one" } });
    fireEvent.click(button(en.ResumeForm.bar.save));

    fireEvent.click(screen.getByRole("link", { name: "CVs" }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: en.DiscardDialog.discard }));
    answer.answer(json(200, { ...savedCv(), id: "resume-new", name: "New one" }));

    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/cvs"));
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("the leave dialog closes when the save ends first, and the page says so", async () => {
    const answer = deferred();
    routes({ [READ]: () => json(200, savedCv()), [REVISE]: () => answer.response() });
    renderWithProviders(<ResumeSection id="resume-1" />);
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Mine" } });
    fireEvent.click(button(en.ResumeForm.bar.save));

    fireEvent.click(screen.getByRole("link", { name: "CVs" }));
    await screen.findByRole("alertdialog");
    answer.answer(json(200, { ...savedCv(), name: "Mine", version: 2 }));

    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(await screen.findByText(en.ResumeForm.saved)).toBeTruthy();
    expect(router.push).not.toHaveBeenCalled();
  });
});
