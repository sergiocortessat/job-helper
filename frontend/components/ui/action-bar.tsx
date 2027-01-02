import type { ReactNode } from "react";

/**
 * The actions of what is on screen, fixed at the bottom of the phone, above the menu. Each one
 * takes a share of the width. The page leaves room for the bar (app/globals.css).
 */
export function ActionBar({ children }: { children: ReactNode }) {
  return (
    <div
      data-action-bar
      className="fixed inset-x-0 bottom-(--menu-height) z-10 flex h-(--save-bar-height) items-center justify-center gap-3 border-t bg-card px-4 [&>*]:min-w-0 [&>*]:flex-1"
    >
      {children}
    </div>
  );
}
