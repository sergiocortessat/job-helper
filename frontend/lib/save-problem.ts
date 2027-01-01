import { apiErrorKind } from "@/lib/api/errors";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";

/** A field of a form, such as `roles.0.title`, and the key of its error text. */
export type FieldProblem = { path: string; message: string };

export type SaveProblem =
  /** `other` is true when something was rejected that no field of the form holds. */
  | ((
      | { kind: "fields"; other: boolean }
      | { kind: "changed"; loadFailed: boolean }
      | { kind: "noAnswer" | "databaseDown" | "gone" | "unknown" }
    ) & {
      /** Found by checking for changes and not by a save: its notice does not take the focus. */
      quiet?: boolean;
    })
  /** The API did not delete the item. */
  | { kind: "deletion"; reason: DeleteProblem; quiet?: undefined };

/** Why the API did not delete. */
export type DeleteProblem =
  | { kind: "changed" | "gone" | "noAnswer" | "databaseDown" | "unknown" }
  /** `profiles` use the CV. It is `null` when their names could not be loaded. */
  | { kind: "inUse"; profiles: { id: string; name: string }[] | null };

/** Why the API did not save, and the fields it rejected. */
export type Refusal = { problem: SaveProblem; fields: FieldProblem[] };

/** The error codes of the API for one kind of item. */
type Codes = { changed: string; notFound: string; nameTaken: string; rejected: string[] };

/**
 * Reads the error of a save. `readField` gives the field of the form that a field of the API
 * stands for, or `null` when the form has none.
 */
export function readRefusal(
  error: unknown,
  codes: Codes,
  readField: (field: string) => FieldProblem | null,
): Refusal {
  const only = (problem: SaveProblem) => ({ problem, fields: [] });

  const kind = apiErrorKind(error);
  if (kind === "apiDown") return only({ kind: "noAnswer" });
  if (kind === "databaseDown") return only({ kind: "databaseDown" });

  const body = (error as Partial<ErrorResponse> | null)?.error;
  const code = body?.code ?? "";
  if (code === codes.changed) return only({ kind: "changed", loadFailed: false });
  if (code === codes.notFound) return only({ kind: "gone" });
  if (code === codes.nameTaken) {
    return {
      problem: { kind: "fields", other: false },
      fields: [{ path: "name", message: "nameTaken" }],
    };
  }
  if (!codes.rejected.includes(code)) return only({ kind: "unknown" });

  const fields = new Map<string, FieldProblem>();
  let other = false;
  for (const detail of body?.details ?? []) {
    const found = detail.field ? readField(detail.field) : null;
    if (found) {
      fields.set(found.path, found);
    } else {
      other = true;
    }
  }
  if (fields.size === 0) other = true;
  return { problem: { kind: "fields", other }, fields: [...fields.values()] };
}

/** Reads the error of a deletion. */
export function readDeleteProblem(
  error: unknown,
  codes: { changed: string; notFound: string },
): DeleteProblem {
  const kind = apiErrorKind(error);
  if (kind === "apiDown") return { kind: "noAnswer" };
  if (kind === "databaseDown") return { kind: "databaseDown" };

  const code = (error as Partial<ErrorResponse> | null)?.error?.code;
  if (code === codes.changed) return { kind: "changed" };
  if (code === codes.notFound) return { kind: "gone" };
  return { kind: "unknown" };
}
