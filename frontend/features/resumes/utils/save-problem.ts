import {
  type DeleteProblem,
  type Refusal,
  readDeleteProblem,
  readRefusal,
} from "@/lib/save-problem";
import type { ResumeFormValues } from "../types/resume-form";

const NAME_LIMIT = 100;

/** The text for a rejected value: chosen by the field and by what was sent. */
function messageFor(path: string, value: string): string {
  const empty = value.trim() === "";

  if (path === "name") {
    if (empty) return "nameEmpty";
    // Counted by character, as the API does.
    return [...value.trim()].length > NAME_LIMIT ? "nameLong" : "cannotSave";
  }
  if (!empty) return "cannotSave";
  if (path === "fullName") return "fullName";
  if (/^textSections\.\d+\.title$/.test(path)) return "sectionTitle";
  if (/^skills\.\d+\.title$/.test(path)) return "groupName";
  if (/^roles\.\d+\.title$/.test(path)) return "jobTitle";
  if (/^projects\.\d+\.title$/.test(path)) return "projectTitle";
  if (/\.bullets\.\d+\.text$/.test(path)) return "line";
  return "cannotSave";
}

/** The field of the form that a field of the API's error stands for, if there is one. */
function formPath(field: string, formPaths: Record<string, string>): string | null {
  const path = field.replace(/^body\./, "").replace(/^content\./, "");

  if (path === "name") return "name";
  if (path === "full_name") return "fullName";

  // The name of a detail may hold dots. ".[key]" marks an error in the name itself.
  const contact = /^contact\.(.+?)(\.\[key\])?$/.exec(path);
  if (contact) {
    const row = formPaths[`contact.${contact[1]}`];
    return row ? `${row}.${contact[2] ? "name" : "value"}` : null;
  }

  const section = /^(sections\.\d+)\.(title|text)$/.exec(path);
  if (section) {
    const item = formPaths[section[1]];
    return item ? `${item}.${section[2]}` : null;
  }

  const itemField =
    /^(roles\.\d+\.(title|period|company|location)|projects\.\d+\.(title|note))$|^(roles|projects)\.\d+\.bullets\.\d+\.text$/;
  return itemField.test(path) ? path : null;
}

function textAt(values: ResumeFormValues, path: string): string {
  let found: unknown = values;
  for (const key of path.split(".")) {
    found = (found as Record<string, unknown> | undefined)?.[key];
  }
  return typeof found === "string" ? found : "";
}

const CODES = {
  changed: "RESUME_CHANGED",
  notFound: "RESUME_NOT_FOUND",
  nameTaken: "RESUME_NAME_TAKEN",
  rejected: ["INVALID_RESUME", "INVALID_REQUEST"],
};

/** Why the API did not save, and the fields it rejected. `values` are what was sent. */
export function saveProblem(
  error: unknown,
  values: ResumeFormValues,
  formPaths: Record<string, string>,
): Refusal {
  return readRefusal(error, CODES, (field) => {
    const path = formPath(field, formPaths);
    return path ? { path, message: messageFor(path, textAt(values, path)) } : null;
  });
}

/** Why the API did not delete. */
export function deleteProblem(error: unknown): DeleteProblem {
  return readDeleteProblem(error, CODES);
}
