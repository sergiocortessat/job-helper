import type { LoadState } from "@/lib/load-state";

/** What to show while a page waits for several answers, or `null` when all have arrived. */
export function waitFor(...views: { kind: string }[]): LoadState | null {
  const states = views as (LoadState | { kind: "ready" })[];
  return (states.find((view) => view.kind === "error") ??
    states.find((view) => view.kind === "retrying") ??
    states.find((view) => view.kind === "loading") ??
    null) as LoadState | null;
}
