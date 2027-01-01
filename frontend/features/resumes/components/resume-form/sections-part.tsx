"use client";

import { useTranslations } from "next-intl";
import { useFieldArray, useFormContext } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import { ItemGroup } from "@/components/shared/item-group";
import { ItemList } from "@/components/shared/item-list";
import { useRemovalFocus } from "@/hooks/use-removal-focus";
import type { ResumeFormValues } from "../../types/resume-form";
import { ResumeField } from "./resume-field";

/** The text sections, or the groups of skills: both are a title and a text. */
export function SectionsPart({ kind }: { kind: "textSections" | "skills" }) {
  const t = useTranslations(`ResumeForm.${kind}`);
  const { control } = useFormContext<ResumeFormValues>();
  const { fields, append, remove } = useFieldArray({ control, name: kind, keyName: "key" });
  const { listRef, addRef, removeAt } = useRemovalFocus("item", remove);
  const count = t("count", { count: fields.length });

  function add() {
    append(
      { itemId: "", position: null, title: "", text: "" },
      { focusName: `${kind}.${fields.length}.title` },
    );
  }

  return (
    <FormPart part={kind} heading={t("heading")} note={count} summary={count}>
      <ItemList listRef={listRef} addRef={addRef} addLabel={t("add")} onAdd={add}>
        {fields.map((field, index) => (
          <ItemGroup
            key={field.key}
            titlePath={`${kind}.${index}.title`}
            fallback={t("item", { number: index + 1 })}
            removeLabel={t("remove")}
            onRemove={() => removeAt(index)}
          >
            <ResumeField path={`${kind}.${index}.title`} label={t("title")} />
            <ResumeField path={`${kind}.${index}.text`} label={t("text")} multiline />
          </ItemGroup>
        ))}
      </ItemList>
    </FormPart>
  );
}
