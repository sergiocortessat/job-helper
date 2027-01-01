import type { BulletBody, ResumeContentBody } from "@/lib/api/generated/types.gen";
import { CONTACT_NAMES } from "../constants/contact-names";
import type { FormBullet, FormSection, ResumeFormValues } from "../types/resume-form";

/** The form of a CV that the API sent: a saved one, or one just read from a file. */
export function toFormValues(content: ResumeContentBody, name = ""): ResumeFormValues {
  const textSections: FormSection[] = [];
  const skills: FormSection[] = [];
  content.sections.forEach((section, position) => {
    const list = section.is_skill ? skills : textSections;
    list.push({ itemId: section.id ?? "", position, title: section.title, text: section.text });
  });

  return {
    name,
    fullName: content.full_name,
    contact: Object.entries(content.contact).map(([contactName, value]) => ({
      name: contactName,
      value,
      added: false,
    })),
    textSections,
    skills,
    projects: content.projects.map((project) => ({
      itemId: project.id ?? "",
      title: project.title,
      note: project.note,
      bullets: project.bullets.map(toFormBullet),
    })),
    roles: content.roles.map((role) => ({
      itemId: role.id ?? "",
      title: role.title,
      company: role.company,
      period: role.period,
      location: role.location,
      bullets: role.bullets.map(toFormBullet),
    })),
  };
}

export function emptyFormValues(): ResumeFormValues {
  return {
    name: "",
    fullName: "",
    contact: CONTACT_NAMES.map((name) => ({ name, value: "", added: false })),
    textSections: [],
    skills: [],
    projects: [],
    roles: [],
  };
}

function toFormBullet(bullet: BulletBody): FormBullet {
  return { itemId: bullet.id ?? "", text: bullet.text };
}
