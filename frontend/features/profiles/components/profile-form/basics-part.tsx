"use client";

import { useTranslations } from "next-intl";
import { useFormContext, useWatch } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import { Select } from "@/components/ui/select";
import { useSaveFormContext } from "@/hooks/form-context";
import type { ResumeSummaryResponse } from "@/lib/api/generated/types.gen";
import { fieldId } from "@/lib/field-id";
import { COUNTRIES, LANGUAGES } from "../../constants/codes";
import { useNames } from "../../hooks/use-names";
import type { ProfileFormValues } from "../../types/profile-form";
import { NameListField } from "./name-list-field";
import { ProfileTextField } from "./profile-text-field";
import { useProfileField } from "./use-profile-field";

type Props = { resumes: ResumeSummaryResponse[] };

export function BasicsPart({ resumes }: Props) {
  const t = useTranslations("ProfileForm");
  const countries = useNames("region", COUNTRIES).options;
  const languages = useNames("language", LANGUAGES).options;

  return (
    <FormPart
      part="basics"
      layout="stacked"
      heading={t("basics.heading")}
      note={t("basics.note")}
      summary={<BasicsSummary resumes={resumes} />}
    >
      <ProfileTextField path="name" label={t("fields.name")} />
      <CvField resumes={resumes} />
      <CountryField options={countries} />
      <NameListField name="acceptedLanguages" options={languages} />
    </FormPart>
  );
}

function CvField({ resumes }: Props) {
  const t = useTranslations("ProfileForm");
  const { field, error } = useProfileField("resumeId");
  const { saving } = useSaveFormContext();
  const options = resumes.map(({ id, name }) => ({ value: id, label: name }));
  // A saved CV that the list does not have keeps its id, and is not shown as another one.
  if (field.value && !options.some((option) => option.value === field.value)) {
    options.push({ value: field.value, label: t("missingCv") });
  }

  return (
    <Select
      id={fieldId("resumeId")}
      label={t("fields.resumeId")}
      placeholder={t("placeholders.resumeId")}
      error={error}
      value={field.value}
      onValueChange={field.onChange}
      options={options}
      readOnly={saving}
    />
  );
}

function CountryField({ options }: { options: { value: string; label: string }[] }) {
  const t = useTranslations("ProfileForm");
  const { field, error } = useProfileField("workCountry");
  const { saving } = useSaveFormContext();

  return (
    <Select
      searchable
      noResults={t("noResults")}
      id={fieldId("workCountry")}
      label={t("fields.workCountry")}
      hint={t("hints.workCountry")}
      placeholder={t("placeholders.workCountry")}
      removeLabel={(name) => t("values.remove", { value: name })}
      error={error}
      value={field.value}
      onValueChange={field.onChange}
      options={options}
      readOnly={saving}
    />
  );
}

/** On its own, so typing draws only this text again. */
function BasicsSummary({ resumes }: Props) {
  const t = useTranslations("ProfileForm.basics");
  const { nameOf } = useNames("region", COUNTRIES);
  const { control } = useFormContext<ProfileFormValues>();
  const [resumeId, country] = useWatch({ control, name: ["resumeId", "workCountry"] });
  const cv = resumes.find((resume) => resume.id === resumeId)?.name;
  const from = country ? nameOf(country) : "";

  return cv && from ? t("summary", { cv, country: from }) : cv || from;
}
