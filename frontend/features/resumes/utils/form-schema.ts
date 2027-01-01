import { z } from "zod";
import { CONTACT_NAMES, type ContactName } from "../constants/contact-names";

const bullet = z.object({ itemId: z.string(), text: z.string() });
const section = z.object({
  itemId: z.string(),
  position: z.number().nullable(),
  title: z.string(),
  text: z.string(),
});

/** What is wrong with the name of a contact detail; each one is a key of the error texts. */
export type ContactNameProblem = "noName" | "repeatedName" | "digitsName";

/**
 * The shape of the form, and the only checks made here: the names of the contact details, which
 * the API cannot tell apart once they are sent. The API checks everything else.
 *
 * `labels` are the translated names of the known details.
 */
export function formSchema(labels: Record<ContactName, string>) {
  return z.object({
    name: z.string(),
    fullName: z.string(),
    contact: z
      .array(z.object({ name: z.string(), value: z.string(), added: z.boolean() }))
      .superRefine((rows, context) => {
        const same = (text: string) => text.trim().toLowerCase();
        // What an added name cannot repeat: the other names and the labels on screen.
        const taken = new Set<string>();
        for (const row of rows.filter((row) => !row.added)) {
          taken.add(same(row.name));
          const known = CONTACT_NAMES.find((name) => name === row.name);
          if (known) taken.add(same(labels[known]));
        }

        rows.forEach((row, index) => {
          if (!row.added) return;
          const name = same(row.name);
          let problem: ContactNameProblem | null = null;
          if (name === "") {
            problem = row.value.trim() === "" ? null : "noName";
          } else if (taken.has(name)) {
            problem = "repeatedName";
          } else if (/^\d+$/.test(name)) {
            problem = "digitsName";
          }
          taken.add(name);
          if (problem) {
            context.addIssue({ code: "custom", message: problem, path: [index, "name"] });
          }
        });
      }),
    textSections: z.array(section),
    skills: z.array(section),
    projects: z.array(
      z.object({
        itemId: z.string(),
        title: z.string(),
        note: z.string(),
        bullets: z.array(bullet),
      }),
    ),
    roles: z.array(
      z.object({
        itemId: z.string(),
        title: z.string(),
        company: z.string(),
        period: z.string(),
        location: z.string(),
        bullets: z.array(bullet),
      }),
    ),
  });
}
