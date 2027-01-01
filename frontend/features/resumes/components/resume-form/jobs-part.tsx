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

const FIELDS = ["title", "company", "period", "location"] as const;

export function JobsPart() {
  const t = useTranslations("ResumeForm.jobs");
  const { control } = useFormContext<ResumeFormValues>();
  const { fields, append, remove } = useFieldArray({ control, name: "roles", keyName: "key" });
  const { listRef, addRef, removeAt } = useRemovalFocus("item", remove);
  const count = t("count", { count: fields.length });

  function add() {
    append(
      { itemId: "", title: "", company: "", period: "", location: "", bullets: [] },
      { focusName: `roles.${fields.length}.title` },
    );
  }

  return (
    <FormPart part="roles" heading={t("heading")} note={count} summary={count}>
      <ItemList listRef={listRef} addRef={addRef} addLabel={t("add")} onAdd={add}>
        {fields.map((field, index) => (
          <ItemGroup
            key={field.key}
            titlePath={`roles.${index}.title`}
            fallback={t("item", { number: index + 1 })}
            removeLabel={t("remove")}
            onRemove={() => removeAt(index)}
          >
            <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
              {FIELDS.map((name) => (
                <ResumeField key={name} path={`roles.${index}.${name}`} label={t(name)} />
              ))}
            </div>
            <BulletList name={`roles.${index}.bullets`} />
          </ItemGroup>
        ))}
      </ItemList>
    </FormPart>
  );
}
