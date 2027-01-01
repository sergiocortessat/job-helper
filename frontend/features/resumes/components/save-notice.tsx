"use client";

import { useTranslations } from "next-intl";
import { type MouseEvent, useEffect, useId, useRef } from "react";
import { flushSync } from "react-dom";
import { get, useFormContext, useFormState } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { isContactName } from "../constants/contact-names";
import { partOf, useResumeFormContext } from "../hooks/form-context";
import type { ResumeFormValues } from "../types/resume-form";
import { fieldId, fieldPaths } from "../utils/field-paths";
import type { SaveProblem } from "../utils/save-problem";

type Props = {
  /** What the last save said, or `null`. */
  problem: SaveProblem | null;
  isNew: boolean;
  onLoadSaved: () => void;
};

/** Above the form after a failed save. It takes the focus, and links each field in error. */
export function SaveNotice({ problem, isNew, onLoadSaved }: Props) {
  const t = useTranslations("SaveNotice");
  const label = useFieldLabel();
  const headingId = useId();
  const noticeRef = useRef<HTMLElement>(null);
  const { control, getValues } = useFormContext<ResumeFormValues>();
  const { errors } = useFormState({ control });
  const { saving, setPartOpen } = useResumeFormContext();

  // Each failed save gives a new `problem`.
  useEffect(() => {
    if (problem) noticeRef.current?.focus();
  }, [problem]);

  if (!problem) return null;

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

  function goTo(event: MouseEvent, path: string) {
    event.preventDefault();
    // The part has to be open before its field can have the focus.
    flushSync(() => setPartOpen(partOf(path), true));
    const field = document.getElementById(fieldId(path));
    field?.focus();
    field?.scrollIntoView({ block: "nearest" });
  }

  return (
    <section
      ref={noticeRef}
      tabIndex={-1}
      aria-labelledby={headingId}
      className="wrap-anywhere mb-4 flex flex-col items-start gap-2 rounded-surface border-2 border-destructive bg-card p-4 text-card-foreground lg:px-6"
    >
      <h2 id={headingId} className="font-semibold text-destructive text-form-heading">
        {heading}
      </h2>
      <p>{text}</p>
      {paths.length > 0 && (
        <ul className="flex flex-wrap gap-x-5 gap-y-1">
          {paths.map((path) => (
            <li key={path}>
              <a
                href={`#${fieldId(path)}`}
                className="inline-flex min-h-6 items-center underline"
                onClick={(event) => goTo(event, path)}
              >
                {label(path, getValues())}
              </a>
            </li>
          ))}
        </ul>
      )}
      {problem.kind === "fields" && problem.other && <p>{t("other")}</p>}
      {problem.kind === "changed" && (
        <>
          {problem.loadFailed && <p className="text-destructive">{t("changed.loadFailed")}</p>}
          <Button variant="secondary" disabled={saving} focusableWhenDisabled onClick={onLoadSaved}>
            {t("changed.load")}
          </Button>
        </>
      )}
    </section>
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
