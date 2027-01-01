"use client";

import { useTranslations } from "next-intl";
import { type FieldPath, useController, useFormContext } from "react-hook-form";
import type { ProfileFormValues } from "../../types/profile-form";

/** One field of the profile form that is not a plain text, with its error. */
export function useProfileField<Path extends FieldPath<ProfileFormValues>>(path: Path) {
  const t = useTranslations("ProfileForm.errors");
  const { control } = useFormContext<ProfileFormValues>();
  const { field, fieldState } = useController({ control, name: path });
  // A list of job titles has errors of its items, which are not an error of the list.
  const message = fieldState.error?.message;

  return { field, error: message ? t(message) : undefined };
}
