"use client";

import { useTranslations } from "next-intl";
import type { Path } from "react-hook-form";
import { TextField, type TextFieldProps } from "@/components/shared/text-field";
import type { ProfileFormValues } from "../../types/profile-form";

type Props = Omit<TextFieldProps, "path" | "errorText"> & { path: Path<ProfileFormValues> };

/** One text field of the profile form, with the error texts of profiles. */
export function ProfileTextField(props: Props) {
  const t = useTranslations("ProfileForm.errors");
  return <TextField {...props} errorText={(key) => t(key)} />;
}
