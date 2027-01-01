import { apiErrorKind } from "@/lib/api/errors";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import type { ResumeFormValues } from "../types/resume-form";

/** A field of the form, such as `roles.0.title`, and the key of its error text. */
export type FieldProblem = { path: string; message: string };

export type SaveProblem =
  /** `other` is true when something was rejected that no field of the form holds. */
  | { kind: "fields"; other: boolean }
  | { kind: "changed"; loadFailed: boolean }
  | { kind: "noAnswer" | "databaseDown" | "gone" | "unknown" };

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

/** Why the API did not save, and the fields it rejected. `values` are what was sent. */
export function saveProblem(
  error: unknown,
  values: ResumeFormValues,
  formPaths: Record<string, string>,
): { problem: SaveProblem; fields: FieldProblem[] } {
  const only = (problem: SaveProblem) => ({ problem, fields: [] });

  const kind = apiErrorKind(error);
  if (kind === "apiDown") return only({ kind: "noAnswer" });
  if (kind === "databaseDown") return only({ kind: "databaseDown" });

  const body = (error as Partial<ErrorResponse> | null)?.error;
  switch (body?.code) {
    case "RESUME_CHANGED":
      return only({ kind: "changed", loadFailed: false });
    case "RESUME_NOT_FOUND":
      return only({ kind: "gone" });
    case "RESUME_NAME_TAKEN":
      return {
        problem: { kind: "fields", other: false },
        fields: [{ path: "name", message: "nameTaken" }],
      };
    case "INVALID_RESUME":
    case "INVALID_REQUEST": {
      const fields = new Map<string, FieldProblem>();
      let other = false;
      for (const detail of body.details ?? []) {
        const path = detail.field ? formPath(detail.field, formPaths) : null;
        if (path) {
          fields.set(path, { path, message: messageFor(path, textAt(values, path)) });
        } else {
          other = true;
        }
      }
      if (fields.size === 0) other = true;
      return { problem: { kind: "fields", other }, fields: [...fields.values()] };
    }
    default:
      return only({ kind: "unknown" });
  }
}
