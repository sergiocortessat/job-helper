import { describe, expect, it } from "vitest";
import type { ResumeFormValues } from "@/features/resumes/types/resume-form";
import { fieldPaths } from "@/features/resumes/utils/field-paths";
import { saveProblem } from "@/features/resumes/utils/save-problem";
import { emptyFormValues } from "@/features/resumes/utils/to-form-values";
import { toRequest } from "@/features/resumes/utils/to-request";
import { apiError } from "./helpers/resume-fixtures";

const invalid = (...fields: string[]) =>
  apiError(
    "INVALID_REQUEST",
    fields.map((field) => ({ field, message: "rejected" })),
  );

/** A form with one job, one project and one section, all filled in. */
function filledForm(): ResumeFormValues {
  return {
    ...emptyFormValues(),
    name: "Sample CV",
    fullName: "Ana Example",
    textSections: [{ itemId: "", position: null, title: "Profile", text: "Text" }],
    roles: [
      {
        itemId: "",
        title: "Developer",
        company: "Example Corp",
        period: "2020-2024",
        location: "Remote",
        bullets: [{ itemId: "", text: "Shipped" }],
      },
    ],
    projects: [
      { itemId: "", title: "Sample", note: "Note", bullets: [{ itemId: "", text: "Line" }] },
    ],
  };
}

/** The problem of a save that the API rejected for these fields, and the form it was sent from. */
function problemOf(error: unknown, values: ResumeFormValues) {
  const { formPaths } = toRequest(values);
  return saveProblem(error, values, formPaths);
}

describe("field errors: one case per row of the table", () => {
  it.each([
    ["the name of the CV is empty", "body.name", { name: "" }, "name", "nameEmpty"],
    ["the name of the CV is too long", "body.name", { name: "x".repeat(101) }, "name", "nameLong"],
    ["the full name is empty", "body.content.full_name", { fullName: " " }, "fullName", "fullName"],
    [
      "a contact value is rejected",
      "body.content.contact.email",
      { contact: [{ name: "email", value: "bad", added: false }] },
      "contact.0.value",
      "cannotSave",
    ],
    [
      "a section title is empty",
      "body.content.sections.0.title",
      { textSections: [{ itemId: "", position: null, title: "", text: "x" }] },
      "textSections.0.title",
      "sectionTitle",
    ],
    [
      "a group name is empty",
      "body.content.sections.0.title",
      { textSections: [], skills: [{ itemId: "", position: null, title: "", text: "x" }] },
      "skills.0.title",
      "groupName",
    ],
    [
      "a job title is empty",
      "body.content.roles.0.title",
      { roles: [{ ...filledForm().roles[0], title: "" }] },
      "roles.0.title",
      "jobTitle",
    ],
    [
      "a job company is rejected",
      "body.content.roles.0.company",
      { roles: [{ ...filledForm().roles[0], company: "" }] },
      "roles.0.company",
      "cannotSave",
    ],
    [
      "a project title is empty",
      "body.content.projects.0.title",
      { projects: [{ ...filledForm().projects[0], title: "" }] },
      "projects.0.title",
      "projectTitle",
    ],
    [
      "a project note is rejected",
      "body.content.projects.0.note",
      { projects: [{ ...filledForm().projects[0], note: "   " }] },
      "projects.0.note",
      "cannotSave",
    ],
    [
      "a line is empty",
      "body.content.roles.0.bullets.0.text",
      { roles: [{ ...filledForm().roles[0], bullets: [{ itemId: "", text: "" }] }] },
      "roles.0.bullets.0.text",
      "line",
    ],
  ])("maps %s to its field and text", (_case, field, change, path, message) => {
    const values = { ...filledForm(), ...change } as ResumeFormValues;

    const { problem, fields } = problemOf(invalid(field), values);

    expect(problem).toEqual({ kind: "fields", other: false });
    expect(fields).toEqual([{ path, message }]);
  });
});

describe("the name of the CV and the names of details", () => {
  it("says another CV has this name", () => {
    const { problem, fields } = problemOf(apiError("RESUME_NAME_TAKEN"), filledForm());

    expect(problem).toEqual({ kind: "fields", other: false });
    expect(fields).toEqual([{ path: "name", message: "nameTaken" }]);
  });

  it("maps the name of an added detail to its row, not to its value", () => {
    const values = filledForm();
    values.contact = [{ name: "Web", value: "x", added: true }];

    const { fields } = problemOf(invalid("body.content.contact.Web.[key]"), values);

    expect(fields).toEqual([{ path: "contact.0.name", message: "cannotSave" }]);
  });
});

describe("where the errors point after the form changed", () => {
  it("points a section after a merge at its row of the other kind", () => {
    const values = filledForm();
    // Saved text section at 0, a group at 1, a text section at 2: the group sends as sections.1.
    values.textSections = [
      { itemId: "t0", position: 0, title: "T0", text: "x" },
      { itemId: "t1", position: 2, title: "T1", text: "x" },
    ];
    values.skills = [{ itemId: "k0", position: 1, title: "", text: "x" }];

    const { fields } = problemOf(invalid("body.content.sections.1.title"), values);

    expect(fields).toEqual([{ path: "skills.0.title", message: "groupName" }]);
  });

  it("keeps the row of a detail that the form dropped as empty", () => {
    const values = filledForm();
    values.contact = [
      { name: "title", value: "", added: false },
      { name: "email", value: "bad", added: false },
    ];

    const { fields } = problemOf(invalid("body.content.contact.email"), values);

    expect(fields).toEqual([{ path: "contact.1.value", message: "cannotSave" }]);
  });
});

describe("errors that no field holds", () => {
  it("says something else was rejected when the field is unknown", () => {
    const { problem, fields } = problemOf(invalid("body.content.unknown"), filledForm());

    expect(problem).toEqual({ kind: "fields", other: true });
    expect(fields).toEqual([]);
  });

  it("says something else was rejected when no field is named", () => {
    const { problem, fields } = problemOf(
      apiError("INVALID_REQUEST", [{ field: null, message: "x" }]),
      filledForm(),
    );

    expect(problem).toEqual({ kind: "fields", other: true });
    expect(fields).toEqual([]);
  });

  it("keeps the field errors and marks the rest as something else", () => {
    const { problem, fields } = problemOf(
      invalid("body.name", "body.content.unknown"),
      filledForm(),
    );

    expect(problem).toEqual({ kind: "fields", other: true });
    expect(fields).toEqual([{ path: "name", message: "cannotSave" }]);
  });
});

describe("failures that are not about fields", () => {
  it.each([
    ["no answer", new TypeError("Failed to fetch"), "noAnswer"],
    ["a timeout", new DOMException("timed out", "TimeoutError"), "noAnswer"],
    ["the database down", apiError("DATABASE_UNAVAILABLE"), "databaseDown"],
    ["a CV that changed", apiError("RESUME_CHANGED"), "changed"],
    ["a CV that is gone", apiError("RESUME_NOT_FOUND"), "gone"],
    ["any other error", apiError("BOOM"), "unknown"],
  ])("reports %s with no field", (_case, error, kind) => {
    const { problem, fields } = problemOf(error, filledForm());

    expect(problem.kind).toBe(kind);
    expect(fields).toEqual([]);
  });
});

describe("field paths", () => {
  it("lists each field once, in the order on screen", () => {
    const paths = fieldPaths(filledForm());

    expect(paths.indexOf("name")).toBeLessThan(paths.indexOf("fullName"));
    expect(new Set(paths).size).toBe(paths.length);
  });
});
