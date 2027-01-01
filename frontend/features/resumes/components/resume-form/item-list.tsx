"use client";

import type { ReactNode, Ref } from "react";
import { Button } from "@/components/ui/button";
import { useResumeFormContext } from "../../hooks/form-context";

type Props = {
  listRef: Ref<HTMLDivElement>;
  addRef: Ref<HTMLButtonElement>;
  addLabel: string;
  onAdd: () => void;
  /** One `ItemGroup` for each item. */
  children: ReactNode;
};

/** The items of a part, divided by lines, and the button that adds one. */
export function ItemList({ listRef, addRef, addLabel, onAdd, children }: Props) {
  const { saving } = useResumeFormContext();

  return (
    <>
      <div ref={listRef} className="flex flex-col gap-5 empty:hidden [&>*+*]:border-t [&>*+*]:pt-5">
        {children}
      </div>
      <Button
        ref={addRef}
        variant="secondary"
        className="self-start"
        disabled={saving}
        onClick={onAdd}
      >
        {addLabel}
      </Button>
    </>
  );
}
