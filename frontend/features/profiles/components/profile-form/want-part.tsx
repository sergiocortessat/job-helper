"use client";

import { useTranslations } from "next-intl";
import { useFormContext, useWatch } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import type { ProfileFormValues } from "../../types/profile-form";
import { ProfileTextField } from "./profile-text-field";

export function WantPart() {
  const t = useTranslations("ProfileForm");

  return (
    <FormPart part="want" layout="stacked" heading={t("want.heading")} summary={<WantSummary />}>
      <ProfileTextField
        path="lookingFor"
        label={t("fields.lookingFor")}
        hint={t("hints.lookingFor")}
        multiline
        tall
      />
    </FormPart>
  );
}

/** On its own, so typing draws only this text again. */
function WantSummary() {
  const t = useTranslations("ProfileForm.want");
  const { control } = useFormContext<ProfileFormValues>();
  const text = useWatch({ control, name: "lookingFor" });

  return text.trim() ? t("written") : "";
}
