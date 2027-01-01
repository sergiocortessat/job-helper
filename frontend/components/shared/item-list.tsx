"use client";

import type { ReactNode, Ref } from "react";
import { useId } from "react";
import { Button } from "@/components/ui/button";
import { useSaveFormContext } from "@/hooks/form-context";

type Props = {
  listRef: Ref<HTMLDivElement>;
  addRef: Ref<HTMLButtonElement>;
  addLabel: string;
  /** On the "Add" button, for a link to an error of the list. */
  addId?: string;
  /** What is wrong with the list as a whole, under the button. */
  error?: string;
  onAdd: () => void;
  /** One `ItemGroup` for each item. */
  children: ReactNode;
};

/** The items of a part, divided by lines, and the button that adds one. */
export function ItemList(props: Props) {
  const { listRef, addRef, addLabel, addId, error, onAdd, children } = props;
  const { saving } = useSaveFormContext();
  const errorId = useId();

  return (
    <>
      <div ref={listRef} className="flex flex-col gap-5 empty:hidden [&>*+*]:border-t [&>*+*]:pt-5">
        {children}
      </div>
      <Button
        ref={addRef}
        id={addId}
        aria-describedby={error ? errorId : undefined}
        variant="secondary"
        className="self-start"
        disabled={saving}
        onClick={onAdd}
      >
        {addLabel}
      </Button>
      {error && (
        <p id={errorId} className="text-destructive text-sm">
          {error}
        </p>
      )}
    </>
  );
}
