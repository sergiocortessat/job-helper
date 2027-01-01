"use client";

import { useTranslations } from "next-intl";
import { useFormContext, useWatch } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import type { ResumeFormValues } from "../../types/resume-form";
import { ResumeField } from "./resume-field";

export function NamePart() {
  const t = useTranslations("ResumeForm.name");
  return (
    <FormPart part="name" heading={t("heading")} note={t("note")} summary={<NameSummary />}>
      <ResumeField path="name" label={t("label")} />
    </FormPart>
  );
}

/** On its own, so typing draws only this text again. */
function NameSummary() {
  const { control } = useFormContext<ResumeFormValues>();
  return useWatch({ control, name: "name" });
}
