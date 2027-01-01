import { Field } from "@base-ui/react/field";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";
import { controlClasses } from "./input";

/** A long text. The box grows with what is typed, where the browser can do that. */
export function Textarea({
  id,
  className,
  autoComplete = "off",
  ...props
}: ComponentProps<"textarea">) {
  return (
    <Field.Control
      id={id}
      render={
        <textarea
          autoComplete={autoComplete}
          className={cn(controlClasses, "field-sizing-content resize-y py-2.5", className)}
          {...props}
        />
      }
    />
  );
}
