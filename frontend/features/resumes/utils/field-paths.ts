import type { Path } from "react-hook-form";
import type { ResumeFormValues } from "../types/resume-form";

/** The part of the form that holds a field, such as `contact` for `fullName`. */
export function partOf(path: string): string {
  const first = path.split(".")[0];
  return first === "fullName" ? "contact" : first;
}

/** Every field of the form, in the order on screen. */
export function fieldPaths(values: ResumeFormValues): Path<ResumeFormValues>[] {
  return [
    "name",
    "fullName",
    ...values.contact.flatMap((_, i) => [`contact.${i}.name`, `contact.${i}.value`] as const),
    ...values.textSections.flatMap(
      (_, i) => [`textSections.${i}.title`, `textSections.${i}.text`] as const,
    ),
    ...values.skills.flatMap((_, i) => [`skills.${i}.title`, `skills.${i}.text`] as const),
    ...values.roles.flatMap((role, i) => [
      `roles.${i}.title` as const,
      `roles.${i}.company` as const,
      `roles.${i}.period` as const,
      `roles.${i}.location` as const,
      ...role.bullets.map((_, j) => `roles.${i}.bullets.${j}.text` as const),
    ]),
    ...values.projects.flatMap((project, i) => [
      `projects.${i}.title` as const,
      `projects.${i}.note` as const,
      ...project.bullets.map((_, j) => `projects.${i}.bullets.${j}.text` as const),
    ]),
  ];
}
