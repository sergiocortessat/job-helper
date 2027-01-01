"use client";

import { useTranslations } from "next-intl";
import { type Ref, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";

type Props = {
  isNew: boolean;
  saving: boolean;
  discardRef: Ref<HTMLButtonElement>;
  onDiscard: () => void;
  onSave: () => void;
};

/** Stays at the bottom of the screen, above the menu of the phone. */
export function SaveBar({ isNew, saving, discardRef, onDiscard, onSave }: Props) {
  const t = useTranslations("ResumeForm.bar");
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
        <p>{isNew ? t("notSaved") : t("changed")}</p>
        <div className="grid grid-cols-2 gap-3 lg:flex">
          <Button
            ref={discardRef}
            variant="secondary"
            disabled={saving}
            focusableWhenDisabled
            onClick={onDiscard}
          >
            {t("discard")}
          </Button>
          <Button disabled={saving} focusableWhenDisabled onClick={onSave}>
            {t("save")}
          </Button>
        </div>
      </div>
    </div>
  );
}
