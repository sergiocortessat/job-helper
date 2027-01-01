"use client";

import type { ReactNode } from "react";
import { Collapsible, CollapsiblePanel, CollapsibleTrigger } from "@/components/ui/collapsible";
import { useSaveFormContext } from "@/hooks/form-context";
import { useIsDesktop } from "@/hooks/use-is-desktop";
import { cn } from "@/lib/utils";

type Props = {
  /** Names the part, to open and close it on the phone. */
  part: string;
  heading: string;
  /** Under the heading on desktop, such as the number of items. */
  note?: ReactNode;
  /** Under the heading on the phone, where the part may be closed. */
  summary: ReactNode;
  /** On desktop, the heading beside the fields, or above them where the form has two columns. */
  layout?: "beside" | "stacked";
  children: ReactNode;
};

/**
 * One part of the form. On desktop the part is always open; on the phone it folds. The fields are the same elements in both, so a change of width keeps them.
 */
export function FormPart(props: Props) {
  const { part, heading, note, summary, layout = "beside", children } = props;
  const beside = layout === "beside";
  const desktop = useIsDesktop();
  const { openParts, setPartOpen } = useSaveFormContext();

  return (
    <section className="py-4 lg:py-6">
      <Collapsible
        open={desktop || openParts.has(part)}
        onOpenChange={(open) => setPartOpen(part, open)}
      >
        <div className={cn(beside && "lg:grid lg:grid-cols-[15rem_minmax(0,1fr)] lg:gap-8")}>
          {desktop ? (
            <div>
              <h2 className="font-semibold text-form-heading">{heading}</h2>
              {note && <p className="text-muted-foreground text-sm">{note}</p>}
            </div>
          ) : (
            <h2>
              <CollapsibleTrigger>
                <span className="block font-semibold text-form-heading">{heading}</span>
                <span className="block font-normal font-sans text-muted-foreground text-sm">
                  {summary}
                </span>
              </CollapsibleTrigger>
            </h2>
          )}
          <CollapsiblePanel>
            <div className={cn("flex min-w-0 flex-col gap-4 pt-4", beside && "lg:pt-0")}>
              {children}
            </div>
          </CollapsiblePanel>
        </div>
      </Collapsible>
    </section>
  );
}
