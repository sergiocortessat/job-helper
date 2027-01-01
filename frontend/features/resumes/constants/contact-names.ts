/** The contact details with a translated label, in the order of an empty form. */
export const CONTACT_NAMES = [
  "title",
  "email",
  "phone",
  "linkedin",
  "portfolio",
  "github",
  "location",
] as const;

export type ContactName = (typeof CONTACT_NAMES)[number];

export function isContactName(name: string): name is ContactName {
  return (CONTACT_NAMES as readonly string[]).includes(name);
}
