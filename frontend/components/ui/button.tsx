import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cva } from "class-variance-authority";
import { cn } from "@/lib/utils";

// Only one kind of button is used so far. Add variants here when a page needs another.
const buttonVariants = cva(
  "inline-flex min-h-11 shrink-0 items-center justify-center rounded-control bg-primary px-4 font-medium text-base text-primary-foreground whitespace-nowrap select-none transition-colors hover:bg-primary/80 disabled:pointer-events-none disabled:opacity-50",
);

function Button({ className, ...props }: ButtonPrimitive.Props) {
  return (
    <ButtonPrimitive data-slot="button" className={cn(buttonVariants(), className)} {...props} />
  );
}

export { Button, buttonVariants };
