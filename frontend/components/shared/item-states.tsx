"use client";

import type { ReactNode } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Link } from "@/lib/i18n/navigation";
import type { LoadState } from "@/lib/load-state";

type Props = {
  kind: LoadState["kind"] | "notFound";
  loadingText: string;
  /** Why it could not be loaded. Shown when `kind` is `error`. */
  error: ReactNode;
  /** What to say, and where to go, when there is no such item. A list has none. */
  notFound?: { text: string; backHref: string; backText: string };
  retryText: string;
  onRetry: () => void;
};

/** What the page of one item shows while it has no item: loading, an error or "not found". */
export function ItemStates(props: Props) {
  const { kind, loadingText, error, notFound, retryText, onRetry } = props;

  return (
    <div className="rounded-surface bg-card px-4 py-2 text-card-foreground lg:px-6">
      {/* Always on the page, so screen readers announce each change of its text. */}
      <div role="status">
        {(kind === "loading" || kind === "retrying") && (
          <p className="py-4 text-muted-foreground">{loadingText}</p>
        )}
        {kind === "error" && error}
        {kind === "notFound" && <p className="py-4">{notFound?.text}</p>}
      </div>
      {kind === "notFound" && notFound && (
        <Link
          href={notFound.backHref}
          className={buttonVariants({ variant: "secondary", className: "mb-4" })}
        >
          {notFound.backText}
        </Link>
      )}
      {/* Stays on the page while it tries again, so the keyboard focus is not lost. */}
      {(kind === "error" || kind === "retrying") && (
        <Button
          className="mb-4"
          disabled={kind === "retrying"}
          focusableWhenDisabled
          onClick={onRetry}
        >
          {retryText}
        </Button>
      )}
    </div>
  );
}
