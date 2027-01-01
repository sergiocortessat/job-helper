"use client";

import { type Ref, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";

type Props = {
  /** What is not saved yet. */
  status: string;
  discardText: string;
  saveText: string;
  saving: boolean;
  discardRef: Ref<HTMLButtonElement>;
  onDiscard: () => void;
  onSave: () => void;
};

/** Stays at the bottom of the screen, above the menu of the phone. */
export function SaveBar(props: Props) {
  const { status, discardText, saveText, saving, discardRef, onDiscard, onSave } = props;
  const barRef = useRef<HTMLDivElement>(null);

  // The page leaves this much room, so the bar never hides what has the focus (globals.css).
  useEffect(() => {
    const bar = barRef.current;
    if (!bar) return;
    const root = document.documentElement;
    const observer = new ResizeObserver(() => {
      root.style.setProperty("--save-bar-height", `${bar.offsetHeight}px`);
    });
    observer.observe(bar);
    return () => {
      observer.disconnect();
      root.style.removeProperty("--save-bar-height");
    };
  }, []);

  return (
    <div
      ref={barRef}
      className="fixed inset-x-0 bottom-(--menu-height) z-10 border-t bg-card text-card-foreground"
    >
      <div className="page-margins mx-auto flex w-full max-w-content flex-col gap-2 py-3 lg:flex-row lg:items-center lg:justify-between">
        <p>{status}</p>
        <div className="grid grid-cols-2 gap-3 lg:flex">
          <Button
            ref={discardRef}
            variant="secondary"
            disabled={saving}
            focusableWhenDisabled
            onClick={onDiscard}
          >
            {discardText}
          </Button>
          <Button disabled={saving} focusableWhenDisabled onClick={onSave}>
            {saveText}
          </Button>
        </div>
      </div>
    </div>
  );
}
