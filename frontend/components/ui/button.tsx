import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

// The only looks of a button. A new one is added here as a named variant, never in a page.
// A button that stays focusable while disabled has `data-disabled` and not `disabled`.
const buttonVariants = cva(
  "inline-flex min-h-11 shrink-0 items-center justify-center rounded-control px-4 font-medium text-base whitespace-nowrap select-none transition-colors disabled:pointer-events-none disabled:opacity-50 data-disabled:pointer-events-none data-disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-primary text-primary-foreground hover:bg-primary/80",
        secondary: "border border-input bg-card text-card-foreground hover:bg-accent",
        danger: "border border-destructive bg-card text-destructive hover:bg-accent",
        "secondary-icon": "gap-2 border border-input bg-card text-card-foreground hover:bg-accent",
        quiet: "gap-2 px-2 text-foreground hover:bg-accent",
        header: "bg-header-selected text-header-selected-foreground hover:bg-header-selected/80",
        "header-secondary":
          "gap-2 border border-header-border bg-card text-card-foreground hover:bg-accent",
        "header-icon":
          "size-11 border border-header-border bg-card px-0 text-card-foreground hover:bg-accent",
      },
      /** A long name goes onto a second line, where buttons share the width of a phone. */
      wrap: { true: "w-full px-2 py-1 text-center leading-tight whitespace-normal" },
    },
    defaultVariants: { variant: "primary" },
  },
);

type Props = ComponentProps<typeof ButtonPrimitive> & VariantProps<typeof buttonVariants>;

function Button({ className, variant, wrap, ...props }: Props) {
  return (
    <ButtonPrimitive
      data-slot="button"
      className={cn(buttonVariants({ variant, wrap }), className)}
      {...props}
    />
  );
}

export { Button, buttonVariants };
