"use client";

import { type MouseEvent, type ReactNode, useEffect, useId, useRef } from "react";
import { flushSync } from "react-dom";
import { fieldId } from "@/lib/field-id";

type Props = {
  /** The notice takes the focus when it appears, and each time this changes. Without it, never. */
  focusKey?: object;
  heading: string;
  text: string;
  /** The fields in error, each with the text of its link. */
  links?: { path: string; label: string }[];
  /** Opens what holds a field, before its link moves the focus to it. */
  onFollow?: (path: string) => void;
  /** Under the links. */
  children?: ReactNode;
};

/** Above a form, why it could not be saved or its item could not be deleted. */
export function ErrorNotice({ focusKey, heading, text, links = [], onFollow, children }: Props) {
  const headingId = useId();
  const noticeRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!focusKey) return;
    noticeRef.current?.focus();
    // Keeps it clear of the save bar and the menu of the phone.
    noticeRef.current?.scrollIntoView({ block: "nearest" });
  }, [focusKey]);

  function goTo(event: MouseEvent, path: string) {
    event.preventDefault();
    // The part has to be open before its field can have the focus.
    flushSync(() => onFollow?.(path));
    const field = document.getElementById(fieldId(path));
    field?.focus();
    field?.scrollIntoView({ block: "nearest" });
  }

  return (
    <section
      ref={noticeRef}
      tabIndex={-1}
      aria-labelledby={headingId}
      className="wrap-anywhere mb-4 flex flex-col items-start gap-2 rounded-surface border-2 border-destructive bg-card p-4 text-card-foreground lg:px-6"
    >
      <h2 id={headingId} className="font-semibold text-destructive text-form-heading">
        {heading}
      </h2>
      <p>{text}</p>
      {links.length > 0 && (
        <ul className="flex flex-wrap gap-x-5 gap-y-1">
          {links.map(({ path, label }) => (
            <li key={path}>
              <a
                href={`#${fieldId(path)}`}
                className="inline-flex min-h-6 items-center underline"
                onClick={(event) => goTo(event, path)}
              >
                {label}
              </a>
            </li>
          ))}
        </ul>
      )}
      {children}
    </section>
  );
}
