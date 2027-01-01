"use client";

import { useTranslations } from "next-intl";
import type { Path } from "react-hook-form";
import { TextField, type TextFieldProps } from "@/components/shared/text-field";
import type { ResumeFormValues } from "../../types/resume-form";

type Props = Omit<TextFieldProps, "path" | "errorText"> & { path: Path<ResumeFormValues> };

/** One field of the CV form, with the error texts of CVs. */
export function ResumeField(props: Props) {
  const t = useTranslations("ResumeForm.errors");
  return <TextField {...props} errorText={(key) => t(key)} />;
}
