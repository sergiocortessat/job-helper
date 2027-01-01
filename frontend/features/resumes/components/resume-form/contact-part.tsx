"use client";

import { useTranslations } from "next-intl";
import { useFieldArray, useFormContext, useWatch } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import { Button } from "@/components/ui/button";
import { useSaveFormContext } from "@/hooks/form-context";
import { useIsDesktop } from "@/hooks/use-is-desktop";
import { isContactName } from "../../constants/contact-names";
import type { ResumeFormValues } from "../../types/resume-form";
import { ResumeField } from "./resume-field";

export function ContactPart() {
  const t = useTranslations("ResumeForm.contact");
  const desktop = useIsDesktop();
  const { control } = useFormContext<ResumeFormValues>();
  const { saving } = useSaveFormContext();
  const { fields, append } = useFieldArray({ control, name: "contact", keyName: "key" });

  return (
    <FormPart
      part="contact"
      heading={desktop ? t("heading") : t("phoneHeading")}
      summary={<ContactSummary count={fields.length} />}
    >
      <div className="grid gap-4 lg:grid-cols-2 lg:items-start">
        <ResumeField path="fullName" label={t("fullName")} />
        {fields.map((field, index) => {
          if (!field.added) {
            const label = isContactName(field.name) ? t(`names.${field.name}`) : field.name;
            return <ResumeField key={field.key} path={`contact.${index}.value`} label={label} />;
          }
          return (
            <div key={field.key} className="grid gap-4 lg:col-span-2 lg:grid-cols-2">
              <ResumeField
                path={`contact.${index}.name`}
                label={t("addedName", { number: index + 1 })}
              />
              <ResumeField
                path={`contact.${index}.value`}
                label={t("addedValue", { number: index + 1 })}
              />
            </div>
          );
        })}
      </div>
      <Button
        variant="secondary"
        className="self-start"
        disabled={saving}
        onClick={() =>
          append(
            { name: "", value: "", added: true },
            { focusName: `contact.${fields.length}.name` },
          )
        }
      >
        {t("add")}
      </Button>
    </FormPart>
  );
}

/** On its own, so typing the full name draws only this text again. */
function ContactSummary({ count }: { count: number }) {
  const t = useTranslations("ResumeForm.contact");
  const { control } = useFormContext<ResumeFormValues>();
  const fullName = useWatch({ control, name: "fullName" });
  const details = t("count", { count });

  return fullName ? t("summary", { name: fullName, details }) : details;
}
