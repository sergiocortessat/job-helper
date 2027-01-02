import type { ReactNode } from "react";

type Props = { heading: string; text: string; children?: ReactNode };

/** Says why there is no offer to show, with the way out under it. */
export function EmptyState({ heading, text, children }: Props) {
  return (
    <div className="flex flex-col items-start gap-4 rounded-surface bg-card px-4 py-6 text-card-foreground lg:px-6">
      <div>
        <h2 className="font-semibold text-form-heading">{heading}</h2>
        <p className="text-muted-foreground">{text}</p>
      </div>
      {children}
    </div>
  );
}
