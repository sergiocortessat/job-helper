import { Field } from "@base-ui/react/field";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** The look of a box to write in, shared with the long text. */
export const controlClasses =
  "min-h-11 w-full min-w-0 rounded-control border border-input bg-card px-4 text-base text-card-foreground disabled:opacity-50 aria-invalid:border-2 aria-invalid:border-destructive";

/** One line of text. Inside a `Field` it gets the label, the hint and the error. */
export function Input({ id, className, autoComplete = "off", ...props }: ComponentProps<"input">) {
  return (
    <Field.Control
      id={id}
      render={
        <input autoComplete={autoComplete} className={cn(controlClasses, className)} {...props} />
      }
    />
  );
}
