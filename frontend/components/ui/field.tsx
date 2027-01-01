import { Field as FieldPrimitive } from "@base-ui/react/field";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

type Props = Omit<ComponentProps<typeof FieldPrimitive.Root>, "className"> & {
  label: string;
  /** The label is only read aloud, where what is around already says what the box is. */
  hideLabel?: boolean;
  hint?: string;
  /** When there is a text, the field is shown as wrong. */
  error?: string;
  className?: string;
};

/** A label above an `Input` or a `Textarea`, with an optional hint and error under it. */
export function Field({ label, hideLabel, hint, error, className, children, ...props }: Props) {
  return (
    <FieldPrimitive.Root
      invalid={Boolean(error)}
      className={cn("wrap-anywhere flex min-w-0 flex-col gap-1.5", className)}
      {...props}
    >
      <FieldPrimitive.Label className={cn("font-medium", hideLabel && "sr-only")}>
        {label}
      </FieldPrimitive.Label>
      {children}
      <FieldMessages hint={hint} error={error} />
    </FieldPrimitive.Root>
  );
}

/** The hint and the error under a field or a group, tied to it by Base UI. */
export function FieldMessages({ hint, error }: { hint?: string; error?: string }) {
  return (
    <>
      {hint && (
        <FieldPrimitive.Description className="text-muted-foreground text-sm">
          {hint}
        </FieldPrimitive.Description>
      )}
      {error && (
        <FieldPrimitive.Error match className="text-destructive text-sm">
          {error}
        </FieldPrimitive.Error>
      )}
    </>
  );
}
