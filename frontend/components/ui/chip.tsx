import type { ReactNode } from "react";

/** A short fact about a row, such as its status. It is only read, not pressed. */
export function Chip({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex rounded-chip bg-muted px-2.5 py-0.5 font-medium text-sm">
      {children}
    </span>
  );
}
