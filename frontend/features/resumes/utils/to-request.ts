import type { BulletBody, ResumeContentBody } from "@/lib/api/generated/types.gen";
import type { FormBullet, FormSection, ResumeFormValues } from "../types/resume-form";

export type ResumeRequest = {
  content: ResumeContentBody;
  /**
   * Where each thing that changed place is in the form, such as `sections.2` -> `skills.0` or
   * `contact.email` -> `contact.1`. The API's errors point to what was sent. Projects, jobs and
   * their lines keep their place, so they are not listed.
   */
  formPaths: Record<string, string>;
};

type ListedSection = { section: FormSection; isSkill: boolean; formPath: string };

/** The content to send. The name of the CV is not part of it. */
export function toRequest(values: ResumeFormValues): ResumeRequest {
  const formPaths: Record<string, string> = {};

  const contact: [string, string][] = [];
  values.contact.forEach(({ name, value }, index) => {
    // An empty detail is not sent, and only spaces are empty for the API too.
    if (value.trim() === "") return;
    contact.push([name, value]);
    // The API names a detail in its errors, without the spaces around the name.
    formPaths[`contact.${name.trim()}`] = `contact.${index}`;
  });

  const sections = mergeSections(values.textSections, values.skills);
  sections.forEach((listed, index) => {
    formPaths[`sections.${index}`] = listed.formPath;
  });

  const content: ResumeContentBody = {
    full_name: values.fullName,
    contact: Object.fromEntries(contact),
    sections: sections.map(({ section, isSkill }) => ({
      ...keptId(section.itemId),
      title: section.title,
      text: section.text,
      is_skill: isSkill,
    })),
    projects: values.projects.map((project) => ({
      ...keptId(project.itemId),
      title: project.title,
      note: project.note,
      bullets: project.bullets.map(toBulletBody),
    })),
    roles: values.roles.map((role) => ({
      ...keptId(role.itemId),
      title: role.title,
      company: role.company,
      period: role.period,
      location: role.location,
      bullets: role.bullets.map(toBulletBody),
    })),
  };

  return { content, formPaths };
}

/**
 * The API has one list of text sections and skill groups. Saved ones go back in their order.
 * A new one goes after the last of its kind, or at the end when there is none.
 */
function mergeSections(textSections: FormSection[], skills: FormSection[]): ListedSection[] {
  const all: ListedSection[] = [
    ...textSections.map((section, index) => ({
      section,
      isSkill: false,
      formPath: `textSections.${index}`,
    })),
    ...skills.map((section, index) => ({ section, isSkill: true, formPath: `skills.${index}` })),
  ];
  const merged = all
    .filter(({ section }) => section.position !== null)
    .sort((a, b) => Number(a.section.position) - Number(b.section.position));

  for (const added of all.filter(({ section }) => section.position === null)) {
    const last = merged.findLastIndex((listed) => listed.isSkill === added.isSkill);
    merged.splice(last === -1 ? merged.length : last + 1, 0, added);
  }
  return merged;
}

/** A new item is sent without id. */
function keptId(itemId: string): { id?: string } {
  return itemId ? { id: itemId } : {};
}

function toBulletBody(bullet: FormBullet): BulletBody {
  return { ...keptId(bullet.itemId), text: bullet.text };
}
