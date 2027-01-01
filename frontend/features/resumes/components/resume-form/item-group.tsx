"use client";

import { createContext, type ReactNode, useId } from "react";
import { useFormContext, useWatch } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { useResumeFormContext } from "../../hooks/form-context";
import { useIsDesktop } from "../../hooks/use-is-desktop";
import type { ResumeFormValues } from "../../types/resume-form";

/** The id of the heading of the item around, to say which item a button belongs to. */
export const ItemHeadingId = createContext<string | undefined>(undefined);

type Props = {
  /** The field whose text names the item. */
  titlePath: `${"textSections" | "skills" | "roles" | "projects"}.${number}.title`;
  /** The name while that field is empty, such as "Job 1". */
  fallback: string;
  removeLabel: string;
  onRemove: () => void;
  children: ReactNode;
};

/** A section, a group of skills, a job or a project, as a group named by its heading. */
export function ItemGroup({ titlePath, fallback, removeLabel, onRemove, children }: Props) {
  const headingId = useId();
  const desktop = useIsDesktop();
  const { saving } = useResumeFormContext();
  // At the top on desktop and at the end on the phone.
  const removeButton = (
    <Button
      variant="secondary"
      className="self-start"
      aria-describedby={headingId}
      disabled={saving}
      onClick={onRemove}
    >
      {removeLabel}
    </Button>
  );

  return (
    <fieldset aria-labelledby={headingId} className="flex min-w-0 flex-col gap-4">
      <div className="flex items-center justify-between gap-3">
        <h3
          id={headingId}
          tabIndex={-1}
          data-near="item"
          className="wrap-anywhere min-w-0 font-sans font-semibold"
        >
          <ItemTitle path={titlePath} fallback={fallback} />
        </h3>
        {desktop && removeButton}
      </div>
      <ItemHeadingId value={headingId}>{children}</ItemHeadingId>
      {!desktop && removeButton}
    </fieldset>
  );
}

/** On its own, so typing a title draws only this text again. */
function ItemTitle({ path, fallback }: { path: Props["titlePath"]; fallback: string }) {
  const { control } = useFormContext<ResumeFormValues>();
  const title = useWatch({ control, name: path });
  return title || fallback;
}
