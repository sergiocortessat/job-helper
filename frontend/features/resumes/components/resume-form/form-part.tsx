"use client";

import type { ReactNode } from "react";
import { Collapsible, CollapsiblePanel, CollapsibleTrigger } from "@/components/ui/collapsible";
import { type PartName, useResumeFormContext } from "../../hooks/form-context";
import { useIsDesktop } from "../../hooks/use-is-desktop";

type Props = {
  part: PartName;
  heading: string;
  /** Under the heading on desktop, such as the number of items. */
  note?: ReactNode;
  /** Under the heading on the phone, where the part may be closed. */
  summary: ReactNode;
  children: ReactNode;
};

/**
 * One part of the form. On desktop the heading is on the left and the part is always open; on
 * the phone it folds. The fields are the same elements in both, so a change of width keeps them.
 */
export function FormPart({ part, heading, note, summary, children }: Props) {
  const desktop = useIsDesktop();
  const { openParts, setPartOpen } = useResumeFormContext();

  return (
    <section className="py-4 lg:py-6">
      <Collapsible
        open={desktop || openParts.has(part)}
        onOpenChange={(open) => setPartOpen(part, open)}
      >
        <div className="lg:grid lg:grid-cols-[15rem_minmax(0,1fr)] lg:gap-8">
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
            <div className="flex min-w-0 flex-col gap-4 pt-4 lg:pt-0">{children}</div>
          </CollapsiblePanel>
        </div>
      </Collapsible>
    </section>
  );
}
