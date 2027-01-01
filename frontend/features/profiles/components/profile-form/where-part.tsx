"use client";

import { useTranslations } from "next-intl";
import { useFormContext, useWatch } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import { ChoiceGroup } from "@/components/ui/choice-group";
import { useSaveFormContext } from "@/hooks/form-context";
import { fieldId } from "@/lib/field-id";
import { COUNTRIES, REGIONS, WORKPLACES } from "../../constants/codes";
import { useNames } from "../../hooks/use-names";
import type { ProfileFormValues } from "../../types/profile-form";
import { workplaces } from "../../utils/title-sentence";
import { NameListField } from "./name-list-field";
import { useProfileField } from "./use-profile-field";

const WORLD = "worldwide";

export function WherePart() {
  const t = useTranslations("ProfileForm");
  const countries = useNames("region", COUNTRIES).options;
  const { setValue } = useFormContext<ProfileFormValues>();

  return (
    <FormPart
      part="where"
      layout="stacked"
      heading={t("where.heading")}
      note={t("where.note")}
      summary={<WhereSummary />}
    >
      <RegionsField />
      <NameListField
        name="countries"
        options={countries}
        // A country leaves the whole world.
        onChosen={() => setValue("worldwide", false, { shouldDirty: true })}
      />
      <WorkplaceField />
    </FormPart>
  );
}

/** The regions and "Whole world", which is instead of any region or country. */
function RegionsField() {
  const t = useTranslations("ProfileForm");
  const { field, error } = useProfileField("regions");
  const world = useProfileField("worldwide").field;
  const countries = useProfileField("countries").field;
  const { saving } = useSaveFormContext();

  function choose(chosen: string[]) {
    if (chosen.includes(WORLD) && !world.value) {
      world.onChange(true);
      field.onChange([]);
      countries.onChange({ values: [], draft: "" });
    } else {
      world.onChange(false);
      field.onChange(chosen.filter((code) => code !== WORLD));
    }
  }

  return (
    <ChoiceGroup
      id={fieldId("regions")}
      label={t("fields.regions")}
      error={error}
      options={[...REGIONS, WORLD].map((code) => ({ value: code, label: t(`regions.${code}`) }))}
      values={world.value ? [...field.value, WORLD] : field.value}
      onValuesChange={choose}
      readOnly={saving}
    />
  );
}

function WorkplaceField() {
  const t = useTranslations("ProfileForm");
  const { field, error } = useProfileField("workplace");
  const { saving } = useSaveFormContext();

  return (
    <ChoiceGroup
      id={fieldId("workplace")}
      label={t("fields.workplace")}
      hint={t("hints.workplace")}
      error={error}
      options={WORKPLACES.map((code) => ({ value: code, label: t(`workplaces.${code}`) }))}
      values={field.value}
      onValuesChange={field.onChange}
      readOnly={saving}
    />
  );
}

/** The places and workplaces chosen, such as "Europe, remote or hybrid". */
function WhereSummary() {
  const t = useTranslations("ProfileForm");
  const sentence = useTranslations("ProfileTitle");
  const { nameOf } = useNames("region", COUNTRIES);
  const { control } = useFormContext<ProfileFormValues>();
  const [worldwide, regions, countries, workplace] = useWatch({
    control,
    name: ["worldwide", "regions", "countries", "workplace"],
  });

  return [
    ...(worldwide ? [t(`regions.${WORLD}`)] : regions.map((code) => t(`regions.${code}`))),
    ...countries.values.map(nameOf),
    workplaces(workplace, sentence),
  ]
    .filter(Boolean)
    .join(", ");
}
