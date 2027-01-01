"use client";

import { useTranslations } from "next-intl";
import { useContext, useId } from "react";
import { useFieldArray, useFormContext } from "react-hook-form";
import { ItemHeadingId } from "@/components/shared/item-group";
import { Button } from "@/components/ui/button";
import { useSaveFormContext } from "@/hooks/form-context";
import { useRemovalFocus } from "@/hooks/use-removal-focus";
import type { ResumeFormValues } from "../../types/resume-form";
import { ResumeField } from "./resume-field";

type Props = { name: `${"roles" | "projects"}.${number}.bullets` };

/** "What you did": one box for each line of a job or a project. */
export function BulletList({ name }: Props) {
  const t = useTranslations("ResumeForm.lines");
  const headingId = useId();
  const itemHeadingId = useContext(ItemHeadingId);
  const { control } = useFormContext<ResumeFormValues>();
  const { saving } = useSaveFormContext();
  const { fields, append, remove } = useFieldArray({ control, name, keyName: "key" });
  const { listRef, addRef, removeAt } = useRemovalFocus("line", remove);

  return (
    <fieldset aria-labelledby={headingId} className="flex min-w-0 flex-col gap-3">
      <p id={headingId} className="font-medium">
        {t("heading")}
      </p>
      <div ref={listRef} className="flex flex-col gap-3 empty:hidden lg:gap-2">
        {fields.map((field, index) => (
          <div key={field.key} className="flex flex-col gap-2 lg:flex-row lg:items-start">
            <div className="min-w-0 lg:flex-1">
              <ResumeField
                path={`${name}.${index}.text`}
                label={t("label", { number: index + 1 })}
                hideLabel
                multiline
                rows={1}
                data-near="line"
              />
            </div>
            <Button
              variant="secondary"
              className="self-start"
              aria-label={t("removeLabel", { number: index + 1 })}
              // Every job has a "Remove line 1": this tells whose line it is.
              aria-describedby={itemHeadingId}
              disabled={saving}
              onClick={() => removeAt(index)}
            >
              {t("remove")}
            </Button>
          </div>
        ))}
      </div>
      <Button
        ref={addRef}
        variant="secondary"
        className="self-start"
        disabled={saving}
        onClick={() =>
          append({ itemId: "", text: "" }, { focusName: `${name}.${fields.length}.text` })
        }
      >
        {t("add")}
      </Button>
    </fieldset>
  );
}
