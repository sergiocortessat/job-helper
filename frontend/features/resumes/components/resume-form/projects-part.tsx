"use client";

import { useTranslations } from "next-intl";
import { useFieldArray, useFormContext } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import { ItemGroup } from "@/components/shared/item-group";
import { ItemList } from "@/components/shared/item-list";
import { useRemovalFocus } from "@/hooks/use-removal-focus";
import type { ResumeFormValues } from "../../types/resume-form";
import { BulletList } from "./bullet-list";
import { ResumeField } from "./resume-field";

export function ProjectsPart() {
  const t = useTranslations("ResumeForm.projects");
  const { control } = useFormContext<ResumeFormValues>();
  const { fields, append, remove } = useFieldArray({ control, name: "projects", keyName: "key" });
  const { listRef, addRef, removeAt } = useRemovalFocus("item", remove);
  const count = t("count", { count: fields.length });

  function add() {
    append(
      { itemId: "", title: "", note: "", bullets: [] },
      { focusName: `projects.${fields.length}.title` },
    );
  }

  return (
    <FormPart part="projects" heading={t("heading")} note={count} summary={count}>
      <ItemList listRef={listRef} addRef={addRef} addLabel={t("add")} onAdd={add}>
        {fields.map((field, index) => (
          <ItemGroup
            key={field.key}
            titlePath={`projects.${index}.title`}
            fallback={t("item", { number: index + 1 })}
            removeLabel={t("remove")}
            onRemove={() => removeAt(index)}
          >
            <ResumeField path={`projects.${index}.title`} label={t("title")} />
            <ResumeField path={`projects.${index}.note`} label={t("note")} />
            <BulletList name={`projects.${index}.bullets`} />
          </ItemGroup>
        ))}
      </ItemList>
    </FormPart>
  );
}
