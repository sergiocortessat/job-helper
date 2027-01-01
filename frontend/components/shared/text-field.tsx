"use client";

import { useFormContext, useFormState } from "react-hook-form";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useSaveFormContext } from "@/hooks/form-context";
import { fieldId } from "@/lib/field-id";

export type TextFieldProps = {
  path: string;
  label: string;
  hideLabel?: boolean;
  /** A long text, in a box that grows. */
  multiline?: boolean;
  /** For `useRemovalFocus`. */
  "data-near"?: string;
  rows?: number;
  /** A long text that starts with room for a few lines. */
  tall?: boolean;
  /** Under the box. */
  hint?: string;
  /** The keys that a phone shows. */
  inputMode?: "numeric";
  /** The text for the key of an error. */
  errorText: (key: string) => string;
};

/** One text field of a form, with the error that the last save left on it. */
export function TextField(props: TextFieldProps) {
  const { path, label, hideLabel, multiline, rows, hint, errorText } = props;
  const { register, control, getFieldState } = useFormContext();
  const formState = useFormState({ control, name: path });
  const message = getFieldState(path, formState).error?.message;
  const { saving } = useSaveFormContext();
  const { name, onChange, onBlur, ref } = register(path);
  // Written out name by name, so the design-system check can read that no look is passed on.
  const box = {
    id: fieldId(path),
    readOnly: saving,
    "data-near": props["data-near"],
    inputMode: props.inputMode,
    name,
    onChange,
    onBlur,
    ref,
  };

  return (
    <Field label={label} hideLabel={hideLabel} hint={hint} error={message && errorText(message)}>
      {multiline ? <Textarea rows={rows} tall={props.tall} {...box} /> : <Input {...box} />}
    </Field>
  );
}
