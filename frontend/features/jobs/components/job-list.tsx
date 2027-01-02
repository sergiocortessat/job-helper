"use client";

import { useTranslations } from "next-intl";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ListRows } from "@/components/ui/list-rows";
import { PAGE_SIZE } from "../constants/views";
import type { Row } from "../types/offers";

type Props = {
  rows: Row[];
  /** A `JobRow` for one of them. */
  renderRow: (row: Row) => ReactNode;
};

/**
 * The rows, 25 at first. More are added when the end comes into view, or with the button, which
 * is the way for the keyboard and screen readers. Give it a `key` for each view of the list.
 */
export function JobList({ rows, renderRow }: Props) {
  const t = useTranslations("JobsPage");
  const [limit, setLimit] = useState(PAGE_SIZE);
  /** The row that gets the focus after the button added rows. */
  const [focusAt, setFocusAt] = useState<number | null>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const moreRef = useRef<HTMLButtonElement>(null);
  const shown = Math.min(limit, rows.length);
  const hasMore = shown < rows.length;

  useEffect(() => {
    const button = moreRef.current;
    if (!button || !hasMore) return;
    const observer = new IntersectionObserver(([entry]) => {
      // With the focus on the button, the person decides: rows would push it away.
      if (entry.isIntersecting && document.activeElement !== button) {
        observer.disconnect();
        setLimit(shown + PAGE_SIZE);
      }
    });
    observer.observe(button);
    return () => observer.disconnect();
  }, [shown, hasMore]);

  useEffect(() => {
    if (focusAt === null) return;
    listRef.current?.querySelectorAll("a")[focusAt]?.focus();
    setFocusAt(null);
  }, [focusAt]);

  return (
    <>
      <ListRows ref={listRef}>{rows.slice(0, shown).map(renderRow)}</ListRows>
      {/* Always on the page, so screen readers announce the new number. */}
      <p role="status" className="sr-only">
        {shown > PAGE_SIZE && t("shown", { shown, total: rows.length })}
      </p>
      {hasMore && (
        <Button
          ref={moreRef}
          variant="secondary"
          className="mt-4 w-full"
          onClick={() => {
            setFocusAt(shown);
            setLimit(shown + PAGE_SIZE);
          }}
        >
          {t("showMore")}
        </Button>
      )}
    </>
  );
}
