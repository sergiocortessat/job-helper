"use client";

import { useTranslations } from "next-intl";
import { type Path, useFormContext, useFormState } from "react-hook-form";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useResumeFormContext } from "../../hooks/form-context";
import type { ResumeFormValues } from "../../types/resume-form";
import { fieldId } from "../../utils/field-paths";

type Props = {
  path: Path<ResumeFormValues>;
  label: string;
  hideLabel?: boolean;
  /** A long text, in a box that grows. */
  multiline?: boolean;
  /** For `useRemovalFocus`. */
  "data-near"?: string;
  rows?: number;
};

/** One field of the form, with the error that the last save left on it. */
export function ResumeField(props: Props) {
  const { path, label, hideLabel, multiline, rows } = props;
  const t = useTranslations("ResumeForm.errors");
  const { register, control, getFieldState } = useFormContext<ResumeFormValues>();
  const formState = useFormState({ control, name: path });
  const message = getFieldState(path, formState).error?.message;
  const { saving } = useResumeFormContext();
  const { name, onChange, onBlur, ref } = register(path);
  // Written out name by name, so the design-system check can read that no look is passed on.
  const box = {
    id: fieldId(path),
    readOnly: saving,
    "data-near": props["data-near"],
    name,
    onChange,
    onBlur,
    ref,
  };

  return (
    <Field label={label} hideLabel={hideLabel} error={message && t(message)}>
      {multiline ? <Textarea rows={rows} {...box} /> : <Input {...box} />}
    </Field>
  );
}
