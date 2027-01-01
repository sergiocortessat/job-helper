import { describe, expect, it } from "vitest";
import type { FormSection, ResumeFormValues } from "@/features/resumes/types/resume-form";
import { emptyFormValues, toFormValues } from "@/features/resumes/utils/to-form-values";
import { toRequest } from "@/features/resumes/utils/to-request";
import { copyOf, SAMPLE_CONTENT } from "./helpers/resume-fixtures";

const section = (itemId: string, position: number | null, title = itemId): FormSection => ({
  itemId,
  position,
  title,
  text: `${title} text`,
});

/** A form with the given text sections and skill groups, and nothing else to check. */
function withSections(textSections: FormSection[], skills: FormSection[]): ResumeFormValues {
  return { ...emptyFormValues(), fullName: "Ana Example", textSections, skills };
}

/** The titles of the sections, in the order they are sent. */
function sentTitles(values: ResumeFormValues): string[] {
  return toRequest(values).content.sections.map((item) => item.title);
}

describe("ids", () => {
  it("keeps the id of a saved item and sends its place as it was", () => {
    const { content } = toRequest(toFormValues(SAMPLE_CONTENT, "Sample CV"));

    expect(content.sections.map((item) => item.id)).toEqual(["s-1", "k-1"]);
    expect(content.projects[0].id).toBe("p-1");
    expect(content.projects[0].bullets[0].id).toBe("pb-1");
    expect(content.roles[0].id).toBe("r-1");
    expect(content.roles[0].bullets[0].id).toBe("rb-1");
  });

  it("sends a new item without an id key at all", () => {
    const values = withSections([section("", null, "New")], []);
    const [sent] = toRequest(values).content.sections;

    expect("id" in sent).toBe(false);
  });

  it("keeps the ids of an imported file", () => {
    const { content } = toRequest(toFormValues(SAMPLE_CONTENT));

    expect(content.sections[0]).toMatchObject({ id: "s-1", title: "Profile" });
  });
});

describe("order of the sections", () => {
  // Saved items keep their place in the list that mixes both kinds; a new one has none.
  it.each([
    {
      case: "unchanged",
      texts: [section("t0", 0, "T0"), section("t1", 2, "T1")],
      skills: [section("k0", 1, "K0")],
      added: null,
      expected: ["T0", "K0", "T1"],
    },
    {
      case: "removed, the others keep their order",
      texts: [section("t1", 2, "T1")],
      skills: [section("k0", 1, "K0"), section("k1", 3, "K1")],
      added: null,
      expected: ["K0", "T1", "K1"],
    },
    {
      case: "new text section, after the last text section",
      texts: [section("t0", 0, "T0")],
      skills: [section("k0", 1, "K0"), section("k1", 2, "K1")],
      added: { kind: "text" as const, title: "N" },
      expected: ["T0", "N", "K0", "K1"],
    },
    {
      case: "new group, after the last group",
      texts: [section("t0", 0, "T0"), section("t1", 3, "T1")],
      skills: [section("k0", 1, "K0")],
      added: { kind: "skill" as const, title: "N" },
      expected: ["T0", "K0", "N", "T1"],
    },
    {
      case: "new with no item of its kind, at the end",
      texts: [],
      skills: [section("k0", 0, "K0")],
      added: { kind: "text" as const, title: "N" },
      expected: ["K0", "N"],
    },
  ])("keeps the section order of $case", ({ texts, skills, added, expected }) => {
    const textSections = [...texts];
    const skillSections = [...skills];
    if (added?.kind === "text") textSections.push(section("", null, added.title));
    if (added?.kind === "skill") skillSections.push(section("", null, added.title));

    expect(sentTitles(withSections(textSections, skillSections))).toEqual(expected);
  });

  it("saving an unchanged CV sends the sections in the same order", () => {
    const { content } = toRequest(toFormValues(SAMPLE_CONTENT));

    expect(content.sections).toEqual(SAMPLE_CONTENT.sections);
  });
});

describe("contact details", () => {
  it("drops empty and only-spaces details and keeps the order of the others", () => {
    const values = emptyFormValues();
    values.contact = [
      { name: "title", value: "", added: false },
      { name: "email", value: "ana@example.test", added: false },
      { name: "phone", value: "   ", added: false },
      { name: "github", value: "gh-user", added: false },
    ];

    const { content, formPaths } = toRequest(values);

    expect(Object.keys(content.contact)).toEqual(["email", "github"]);
    expect(content.contact).toEqual({ email: "ana@example.test", github: "gh-user" });
    // The places stay those of the form, so the errors of the API find the right row.
    expect(formPaths).toEqual({ "contact.email": "contact.1", "contact.github": "contact.3" });
  });
});

describe("what is sent", () => {
  it("the request has only the fields of the API", () => {
    const { content } = toRequest(toFormValues(SAMPLE_CONTENT, "Sample CV"));

    expect(Object.keys(content).sort()).toEqual(
      ["contact", "full_name", "projects", "roles", "sections"].sort(),
    );
    expect(Object.keys(content.sections[0]).sort()).toEqual(
      ["id", "is_skill", "text", "title"].sort(),
    );
    expect(Object.keys(content.roles[0]).sort()).toEqual(
      ["bullets", "company", "id", "location", "period", "title"].sort(),
    );
    expect(content).not.toHaveProperty("name");
  });

  it("does not send the name of the CV", () => {
    const values = toFormValues(copyOf(SAMPLE_CONTENT), "Sample CV");

    expect(JSON.stringify(toRequest(values).content)).not.toContain("Sample CV");
  });
});
