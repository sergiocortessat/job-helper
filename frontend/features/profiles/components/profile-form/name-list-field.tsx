"use client";

import { useLocale, useTranslations } from "next-intl";
import { useFormContext } from "react-hook-form";
import { MultiCombobox } from "@/components/ui/multi-combobox";
import { useSaveFormContext } from "@/hooks/form-context";
import { fieldId } from "@/lib/field-id";
import type { Box, ProfileFormValues } from "../../types/profile-form";
import { addName } from "../../utils/to-request";
import { useProfileField } from "./use-profile-field";

type Props = {
  name: "acceptedLanguages" | "countries";
  options: readonly { value: string; label: string }[];
  /** After the chosen values change. */
  onChosen?: (values: string[]) => void;
};

/** A box of values chosen from a fixed list of names. */
export function NameListField({ name, options, onChosen }: Props) {
  const t = useTranslations("ProfileForm");
  const locale = useLocale();
  const { field, error } = useProfileField(name);
  const { getValues } = useFormContext<ProfileFormValues>();
  const { saving } = useSaveFormContext();

  // Read from the form each time: choosing an option changes the values and the text at once.
  function change(part: Partial<Box>) {
    const before = getValues(name);
    const next = { ...before, ...part };
    field.onChange(next);
    if (next.values.length > before.values.length) onChosen?.(next.values);
  }

  return (
    <MultiCombobox
      id={fieldId(name)}
      label={t(`fields.${name}`)}
      hint={t(`hints.${name}`)}
      placeholder={t(`placeholders.${name}`)}
      error={error}
      options={options}
      values={field.value.values}
      onValuesChange={(values) => change({ values })}
      text={field.value.draft}
      onTextChange={(draft) => change({ draft })}
      // Leaving the box adds what is typed when it is one of the names.
      onBlur={() => change(addName(getValues(name), options, locale))}
      removeLabel={(value) => t("values.remove", { value })}
      noResults={t("noResults")}
      readOnly={saving}
    />
  );
}
