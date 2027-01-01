// What the form holds. The API's `id` is kept as `itemId`, because `useFieldArray` has its own
// keys. An item with `itemId: ""` is new.

export type FormContact = {
  name: string;
  value: string;
  /** True when the person added it, so its name can be written. */
  added: boolean;
};

/** A text section or a group of skills. */
export type FormSection = {
  itemId: string;
  /** Its place in the saved list, which mixes both kinds. `null` when new. */
  position: number | null;
  title: string;
  text: string;
};

export type FormBullet = { itemId: string; text: string };

export type FormProject = {
  itemId: string;
  title: string;
  note: string;
  bullets: FormBullet[];
};

export type FormRole = {
  itemId: string;
  title: string;
  company: string;
  period: string;
  location: string;
  bullets: FormBullet[];
};

export type ResumeFormValues = {
  name: string;
  fullName: string;
  contact: FormContact[];
  textSections: FormSection[];
  skills: FormSection[];
  projects: FormProject[];
  roles: FormRole[];
};
