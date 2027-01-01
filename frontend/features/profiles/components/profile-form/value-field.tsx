"use client";

import { useTranslations } from "next-intl";
import { TagInput } from "@/components/ui/tag-input";
import { useSaveFormContext } from "@/hooks/form-context";
import { fieldId } from "@/lib/field-id";
import type { MORE_FILTERS, SKIP_FILTERS } from "../../utils/field-paths";
import { useProfileField } from "./use-profile-field";

type Filter = (typeof MORE_FILTERS | typeof SKIP_FILTERS)[number];

type Props = {
  path: Filter | `jobTitles.${number}.synonyms`;
  /** The key of the label and of the placeholder. */
  name: Filter | "synonyms";
};

/** A box of free values of the profile form. */
export function ValueField({ path, name }: Props) {
  const t = useTranslations("ProfileForm");
  const { field, error } = useProfileField(path);
  const { saving } = useSaveFormContext();

  return (
    <TagInput
      id={fieldId(path)}
      label={t(`fields.${name}`)}
      placeholder={t(`placeholders.${name}`)}
      error={error}
      value={field.value}
      onChange={field.onChange}
      // A company's name may hold a comma.
      commaSeparates={name !== "excludedCompanies"}
      removeLabel={(value) => t("values.remove", { value })}
      messages={{
        added: (value) => t("values.added", { value }),
        removed: (value) => t("values.removed", { value }),
        repeated: (value) => t("values.repeated", { value }),
      }}
      readOnly={saving}
    />
  );
}
