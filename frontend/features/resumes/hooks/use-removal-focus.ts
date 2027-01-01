"use client";

import { useRef } from "react";
import { flushSync } from "react-dom";

/**
 * Keeps the keyboard near after removing from a list: on what takes the removed place, on the
 * one before it, or on the "Add" button when the list is empty.
 *
 * What can receive the focus carries `data-near={kind}`.
 */
export function useRemovalFocus(kind: "item" | "line", remove: (index: number) => void) {
  const listRef = useRef<HTMLDivElement>(null);
  const addRef = useRef<HTMLButtonElement>(null);

  function removeAt(index: number) {
    // The list has to be drawn again before looking for the next one.
    flushSync(() => remove(index));
    const near = listRef.current?.querySelectorAll<HTMLElement>(`[data-near="${kind}"]`) ?? [];
    (near[index] ?? near[near.length - 1] ?? addRef.current)?.focus();
  }

  return { listRef, addRef, removeAt };
}
