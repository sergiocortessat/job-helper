"use client";

import { useTranslations } from "next-intl";
import { get, useFormContext, useFormState } from "react-hook-form";
import { DeleteNotice } from "@/components/shared/delete-notice";
import { ErrorNotice } from "@/components/shared/error-notice";
import { Button } from "@/components/ui/button";
import { useSaveFormContext } from "@/hooks/form-context";
import type { SaveProblem } from "@/lib/save-problem";
import { isContactName } from "../constants/contact-names";
import type { ResumeFormValues } from "../types/resume-form";
import { fieldPaths, partOf } from "../utils/field-paths";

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
export function SaveNotice({ problem, isNew, onLoadSaved }: Props) {
  const t = useTranslations("SaveNotice");
  const label = useFieldLabel();
  const { control, getValues } = useFormContext<ResumeFormValues>();
  const { errors } = useFormState({ control });
  const { saving, setPartOpen } = useSaveFormContext();

  if (!problem) return null;
  if (problem.kind === "deletion") {
    return (
      <DeleteNotice
        texts="ResumeDelete"
        problem={problem}
        loading={saving}
        onLoadSaved={onLoadSaved}
      />
    );
  }

  // Read from the form, so removing an item also removes its link.
  const paths =
    problem.kind === "fields"
      ? fieldPaths(getValues()).filter((path) => get(errors, path) !== undefined)
      : [];
  if (problem.kind === "fields" && paths.length === 0 && !problem.other) return null;

  let heading: string;
  let text: string;
  if (problem.kind !== "fields") {
    heading = t(`${problem.kind}.heading`);
    text = t(`${problem.kind}.text`);
    if (problem.kind === "noAnswer") {
      text = `${text} ${t(isNew ? "noAnswer.newCv" : "noAnswer.savedCv")}`;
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
      links={paths.map((path) => ({ path, label: label(path, getValues()) }))}
      onFollow={(path) => setPartOpen(partOf(path), true)}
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

/** The text of the link to a field, such as "Job 1: job title". */
function useFieldLabel() {
  const t = useTranslations("SaveNotice.labels");
  const names = useTranslations("ResumeForm.contact.names");

  return (path: string, values: ResumeFormValues): string => {
    if (path === "name") return t("name");
    if (path === "fullName") return t("fullName");

    const [area, index, field, line] = path.split(".");
    const number = Number(index) + 1;
    if (area === "contact") {
      const row = values.contact[Number(index)];
      if (field === "name") return t("contactName", { number });
      if (row.added) return row.name.trim() || t("contactValue", { number });
      return isContactName(row.name) ? names(row.name) : row.name;
    }
    if (field === "bullets") {
      const kind = area === "roles" ? "jobLine" : "projectLine";
      return t(kind, { number, line: Number(line) + 1 });
    }
    return t(`${area}.${field}`, { number });
  };
}
