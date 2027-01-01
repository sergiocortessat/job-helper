"use client";

import { useTranslations } from "next-intl";
import { useFormContext, useWatch } from "react-hook-form";
import { FormPart } from "@/components/shared/form-part";
import { Collapsible, CollapsiblePanel, CollapsibleTrigger } from "@/components/ui/collapsible";
import { useSaveFormContext } from "@/hooks/form-context";
import type { ProfileFormValues } from "../../types/profile-form";
import { MORE_FILTERS, SKIP_FILTERS } from "../../utils/field-paths";
import { ProfileTextField } from "./profile-text-field";
import { ValueField } from "./value-field";

export function SkipPart() {
  const t = useTranslations("ProfileForm");

  return (
    <FormPart
      part="skip"
      layout="stacked"
      heading={t("skip.heading")}
      note={t("skip.note")}
      summary={<SkipSummary />}
    >
      {SKIP_FILTERS.map((name) => (
        <ValueField key={name} path={name} name={name} />
      ))}
      <ProfileTextField
        path="maxOfferAgeDays"
        label={t("fields.maxOfferAgeDays")}
        hint={t("hints.maxOfferAgeDays")}
        inputMode="numeric"
      />
      <MoreFilters />
    </FormPart>
  );
}

/** The less used filters, folded until they are asked for or one has an error. */
function MoreFilters() {
  const t = useTranslations("ProfileForm.skip");
  const { control } = useFormContext<ProfileFormValues>();
  const boxes = useWatch({ control, name: [...MORE_FILTERS] });
  const count = boxes.reduce((total, box) => total + box.values.length, 0);
  const { openParts, setPartOpen } = useSaveFormContext();

  return (
    <Collapsible open={openParts.has("more")} onOpenChange={(open) => setPartOpen("more", open)}>
      <CollapsibleTrigger variant="inline">
        {count > 0 ? t("moreCount", { count }) : t("more")}
      </CollapsibleTrigger>
      <CollapsiblePanel>
        <div className="flex flex-col gap-4 pt-4">
          {MORE_FILTERS.map((name) => (
            <ValueField key={name} path={name} name={name} />
          ))}
        </div>
      </CollapsiblePanel>
    </Collapsible>
  );
}

/** How many values are set in the whole part, the oldest offer as one. */
function SkipSummary() {
  const t = useTranslations("ProfileForm.skip");
  const { control } = useFormContext<ProfileFormValues>();
  const boxes = useWatch({ control, name: [...SKIP_FILTERS, ...MORE_FILTERS] });
  const days = useWatch({ control, name: "maxOfferAgeDays" });
  const count = boxes.reduce((total, box) => total + box.values.length, days.trim() ? 1 : 0);

  return t("summary", { count });
}
