import { z } from "zod";
import type { FieldProblem } from "@/lib/save-problem";
import type { ProfileFormValues } from "../types/profile-form";

export const NAME_LIMIT = 100;
const MAX_DAYS = 36_500;

/** A name counted by character, as the API does. */
export const isTooLong = (name: string) => [...name.trim()].length > NAME_LIMIT;

function isAge(text: string): boolean {
  const days = text.trim();
  return days === "" || (/^\d+$/.test(days) && Number(days) >= 1 && Number(days) <= MAX_DAYS);
}

// Each message is a key of the error texts.
const schema = z.object({
  name: z
    .string()
    .refine((name) => name.trim() !== "", "nameEmpty")
    .refine((name) => !isTooLong(name), "nameLong"),
  resumeId: z.string().min(1, "cvEmpty"),
  jobTitles: z
    .array(z.object({ title: z.string().refine((title) => title.trim() !== "", "titleEmpty") }))
    .min(1, "noTitle"),
  maxOfferAgeDays: z.string().refine(isAge, "days"),
});

/**
 * The checks made before sending, all at once. `values` come from `addDrafts`: text left in a box
 * with a fixed list is not one of its names.
 */
export function checkProfile(values: ProfileFormValues): FieldProblem[] {
  const checked = schema.safeParse(values);
  const problems = (checked.error?.issues ?? []).map((issue) => ({
    path: issue.path.join("."),
    message: issue.message,
  }));
  const { worldwide, regions, countries, acceptedLanguages } = values;
  if (!worldwide && regions.length === 0 && countries.values.length === 0) {
    problems.push({ path: "regions", message: "noArea" });
  }
  for (const [path, box] of Object.entries({ countries, acceptedLanguages })) {
    if (box.draft.trim()) problems.push({ path, message: "unknownName" });
  }
  return problems;
}
