"use client";

import { TriangleAlert } from "lucide-react";
import { type ReactNode, type Ref, useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

/** Something for the person to check: the warning colour, an icon and a text. */
export function Notice({ children }: { children: ReactNode }) {
  return (
    <span className="flex items-start gap-2 text-sm text-warning">
      <TriangleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <span className="min-w-0">{children}</span>
    </span>
  );
}

/** A fact about what is on screen, on a quiet ground. */
export function Note({ children }: { children: ReactNode }) {
  return <p className="wrap-anywhere rounded-control bg-muted px-4 py-3">{children}</p>;
}

type ActionNoticeProps = {
  /** The text. It is not a live region: the page announces it. */
  children: ReactNode;
  /** One `secondary` button. */
  action?: ReactNode;
  /** Red, for something that failed. */
  tone?: "error";
  ref?: Ref<HTMLDivElement>;
  /** Where the page scrolls it under the bar of tabs, so it has to stay below that bar. */
  belowTabs?: boolean;
};

/**
 * What happened after an action, on a surface, with what can be done about it. It stays at the
 * top while the list under it is scrolled, and a focused row is never left behind it.
 */
export function ActionNotice({ children, action, tone, ref, belowTabs }: ActionNoticeProps) {
  const boxRef = useRef<HTMLDivElement>(null);

  // The height, for the scroll padding of app/globals.css.
  useEffect(() => {
    const box = boxRef.current;
    if (!box || typeof ResizeObserver === "undefined") return;
    const root = document.documentElement.style;
    const observer = new ResizeObserver(() => {
      root.setProperty("--notice-height", `${box.offsetHeight}px`);
    });
    observer.observe(box);
    return () => {
      observer.disconnect();
      root.removeProperty("--notice-height");
    };
  }, []);

  return (
    <div
      ref={boxRef}
      className={cn("sticky top-0 z-10 mb-3", belowTabs && "lg:top-(--tabs-bar-height)")}
    >
      <div
        ref={ref}
        tabIndex={-1}
        className={cn(
          "flex items-center justify-between gap-3 rounded-surface border bg-card py-3 pr-4 pl-5 text-card-foreground",
          tone === "error" && "border-destructive text-destructive",
        )}
      >
        <p className="wrap-anywhere min-w-0">{children}</p>
        {action}
      </div>
    </div>
  );
}
