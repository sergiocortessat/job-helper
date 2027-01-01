import { Collapsible as CollapsiblePrimitive } from "@base-ui/react/collapsible";
import { ChevronDown } from "lucide-react";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** A part that folds: a `CollapsibleTrigger` and the `CollapsiblePanel` that it opens. */
export const Collapsible = CollapsiblePrimitive.Root;

type TriggerProps = Omit<ComponentProps<typeof CollapsiblePrimitive.Trigger>, "className"> & {
  className?: string;
};

export function CollapsibleTrigger({ className, children, ...props }: TriggerProps) {
  return (
    <CollapsiblePrimitive.Trigger
      className={cn(
        "group flex min-h-11 w-full items-center justify-between gap-3 rounded-control text-left",
        className,
      )}
      {...props}
    >
      <span className="wrap-anywhere min-w-0">{children}</span>
      <ChevronDown
        aria-hidden="true"
        className="size-5 shrink-0 group-data-panel-open:rotate-180"
      />
    </CollapsiblePrimitive.Trigger>
  );
}

/** Stays in the page while closed, so what was typed in it is kept. */
export function CollapsiblePanel(props: ComponentProps<typeof CollapsiblePrimitive.Panel>) {
  return <CollapsiblePrimitive.Panel keepMounted {...props} />;
}
