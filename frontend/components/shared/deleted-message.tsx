"use client";

import { useTranslations } from "next-intl";
import { type RefObject, useEffect, useState } from "react";
import type { createHandOver } from "@/lib/hand-over";

type Props = {
  /** Where the page that deleted left the name. */
  handOver: ReturnType<typeof createHandOver<{ id: string; name: string }>>;
  /** The address that opened after deleting. */
  at: "/cvs" | "/profiles";
  /** The page title, which takes the focus when there is a message. */
  titleRef: RefObject<HTMLHeadingElement | null>;
};

/** Says what was just deleted, on the page that opens after it, until the person leaves. */
export function DeletedMessage({ handOver, at, titleRef }: Props) {
  const t = useTranslations("Delete");
  const [name] = useState(() => handOver.peek(at)?.name);
  // Set after the first draw, so screen readers announce it.
  const [shown, setShown] = useState(false);

  useEffect(() => {
    if (!name) return;
    setShown(true);
    handOver.forget();
    titleRef.current?.focus();
  }, [name, handOver, titleRef]);

  if (!name) return null;

  return (
    // On the page before its text, so screen readers announce the text when it arrives.
    <div role="status">
      {shown && <p className="wrap-anywhere mb-4 font-medium">{t("deleted", { name })}</p>}
    </div>
  );
}
