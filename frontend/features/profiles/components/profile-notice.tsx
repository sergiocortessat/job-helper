"use client";

import { useTranslations } from "next-intl";
import { get, useFormContext, useFormState } from "react-hook-form";
import { DeleteNotice } from "@/components/shared/delete-notice";
import { ErrorNotice } from "@/components/shared/error-notice";
import { Button } from "@/components/ui/button";
import { useSaveFormContext } from "@/hooks/form-context";
import { useIsDesktop } from "@/hooks/use-is-desktop";
import type { SaveProblem } from "@/lib/save-problem";
import type { ProfileFormValues } from "../types/profile-form";
import { fieldPaths, partsOf } from "../utils/field-paths";

type Props = {
  /** What the last save said, or `null`. */
  problem: SaveProblem | null;
  isNew: boolean;
  onLoadSaved: () => void;
};

/**
 * Above the form after a failed save, where it takes the focus and links each field in error, or
 * after a check that found changes.
 */
export function ProfileNotice({ problem, isNew, onLoadSaved }: Props) {
  const t = useTranslations("ProfileNotice");
  const label = useFieldLabel();
  const desktop = useIsDesktop();
  const { control, getValues } = useFormContext<ProfileFormValues>();
  const { errors } = useFormState({ control });
  const { saving, setPartOpen } = useSaveFormContext();

  if (!problem) return null;
  if (problem.kind === "deletion") {
    return (
      <DeleteNotice
        texts="ProfileDelete"
        problem={problem}
        loading={saving}
        onLoadSaved={onLoadSaved}
      />
    );
  }

  // Read from the form, so removing a job title also removes its link.
  const paths =
    problem.kind === "fields"
      ? fieldPaths(getValues(), desktop).filter((path) => get(errors, `${path}.message`))
      : [];
  if (problem.kind === "fields" && paths.length === 0 && !problem.other) return null;

  let heading: string;
  let text: string;
  if (problem.kind !== "fields") {
    heading = t(`${problem.kind}.heading`);
    text = t(`${problem.kind}.text`);
    if (problem.kind === "noAnswer") {
      text = `${text} ${t(isNew ? "noAnswer.newProfile" : "noAnswer.savedProfile")}`;
    }
  } else if (paths.length > 0) {
    heading = t("fields.heading", { count: paths.length });
    text = t("fields.text", { count: paths.length });
  } else {
    heading = t("otherOnly.heading");
    text = t("otherOnly.text");
  }

  return (
    <ErrorNotice
      // Each failed save gives a new `problem`.
      focusKey={problem.quiet ? undefined : problem}
      heading={heading}
      text={text}
      links={paths.map((path) => ({ path, label: label(path) }))}
      onFollow={(path) => {
        for (const part of partsOf(path)) setPartOpen(part, true);
      }}
    >
      {problem.kind === "fields" && problem.other && <p>{t("other")}</p>}
      {problem.kind === "changed" && (
        <>
          {problem.loadFailed && <p className="text-destructive">{t("changed.loadFailed")}</p>}
          <Button variant="secondary" disabled={saving} focusableWhenDisabled onClick={onLoadSaved}>
            {t("changed.load")}
          </Button>
        </>
      )}
    </ErrorNotice>
  );
}

/** The text of the link to a field, such as "Job title 1". */
function useFieldLabel() {
  const t = useTranslations("ProfileNotice.labels");
  const fields = useTranslations("ProfileForm.fields");

  return (path: string): string => {
    const job = /^jobTitles\.(\d+)\.(title|synonyms)$/.exec(path);
    return job ? t(job[2], { number: Number(job[1]) + 1 }) : fields(path);
  };
}
