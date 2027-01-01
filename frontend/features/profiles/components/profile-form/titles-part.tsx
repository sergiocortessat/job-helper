"use client";

import { useTranslations } from "next-intl";
import { useFieldArray, useFormContext, useFormState, useWatch } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import { ItemGroup } from "@/components/shared/item-group";
import { ItemList } from "@/components/shared/item-list";
import { useRemovalFocus } from "@/hooks/use-removal-focus";
import { fieldId } from "@/lib/field-id";
import type { ProfileFormValues } from "../../types/profile-form";
import { ProfileTextField } from "./profile-text-field";
import { ValueField } from "./value-field";

export function TitlesPart() {
  const t = useTranslations("ProfileForm");
  const { control } = useFormContext<ProfileFormValues>();
  const { fields, append, remove } = useFieldArray({ control, name: "jobTitles", keyName: "key" });
  const { errors } = useFormState({ control, name: "jobTitles" });
  const { listRef, addRef, removeAt } = useRemovalFocus("item", remove);
  const error = errors.jobTitles?.message;

  function add() {
    append(
      { title: "", synonyms: { values: [], draft: "" } },
      { focusName: `jobTitles.${fields.length}.title` },
    );
  }

  return (
    <FormPart
      part="titles"
      layout="stacked"
      heading={t("titles.heading")}
      note={t("titles.note")}
      summary={<TitlesSummary />}
    >
      <ItemList
        listRef={listRef}
        addRef={addRef}
        addLabel={t("titles.add")}
        addId={fieldId("jobTitles")}
        error={error && t(`errors.${error}`)}
        onAdd={add}
      >
        {fields.map((field, index) => (
          <ItemGroup
            key={field.key}
            titlePath={`jobTitles.${index}.title`}
            fallback={t("titles.item", { number: index + 1 })}
            removeLabel={t("titles.remove")}
            onRemove={() => removeAt(index)}
          >
            <ProfileTextField path={`jobTitles.${index}.title`} label={t("fields.jobTitle")} />
            <ValueField path={`jobTitles.${index}.synonyms`} name="synonyms" />
          </ItemGroup>
        ))}
      </ItemList>
    </FormPart>
  );
}

/** On its own, so typing a title draws only this text again. */
function TitlesSummary() {
  const { control } = useFormContext<ProfileFormValues>();
  const jobs = useWatch({ control, name: "jobTitles" });

  return jobs
    .map((job) => job.title.trim())
    .filter(Boolean)
    .join(", ");
}
