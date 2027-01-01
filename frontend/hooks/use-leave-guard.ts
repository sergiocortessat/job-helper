"use client";

// The App Router cannot stop a navigation, so each way of leaving is stopped on its own:
// a link of the web app, the browser's back and forward buttons, and leaving the document
// (reload, closing the tab, another site), where only the browser may ask.
//
// The browser lets a page stop back or forward only if the person has done something in it since
// the last time it was stopped, and only where `window.navigation` exists.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

/**
 * Asks before the person leaves while `unsaved` is true. Show a dialog while `asking` is true,
 * and call `stay` or `leave` with the answer.
 */
export function useLeaveGuard(unsaved: boolean) {
  const router = useRouter();
  const [pending, setPending] = useState<{ go: () => void } | null>(null);
  // Set once the person chooses to leave, so nothing asks again on the way out.
  const left = useRef(false);

  useEffect(() => {
    if (!unsaved) return;

    function onBeforeUnload(event: BeforeUnloadEvent) {
      if (!left.current) event.preventDefault();
    }

    function onClick(event: MouseEvent) {
      const opened = openedLink(event);
      if (left.current || !opened) return;
      // The `Link` of Next.js does nothing when the click is already cancelled.
      event.preventDefault();
      const { link, path } = opened;
      // Clicked again, so the link does what it would have done the first time.
      setPending({ go: () => (link.isConnected ? link.click() : router.push(path)) });
    }

    function onTraverse(event: NavigateEvent) {
      if (left.current || event.navigationType !== "traverse" || !event.cancelable) return;
      event.preventDefault();
      const { key } = event.destination;
      setPending({ go: () => window.navigation.traverseTo(key) });
    }

    const navigation = "navigation" in window ? window.navigation : undefined;
    window.addEventListener("beforeunload", onBeforeUnload);
    // Before the link's own handler.
    window.addEventListener("click", onClick, true);
    navigation?.addEventListener("navigate", onTraverse);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
      window.removeEventListener("click", onClick, true);
      navigation?.removeEventListener("navigate", onTraverse);
      // With nothing left to lose, such as after a save, there is nothing to ask.
      setPending(null);
    };
  }, [unsaved, router]);

  return {
    asking: unsaved && pending !== null,
    stay: () => setPending(null),
    leave: () => {
      left.current = true;
      pending?.go();
      setPending(null);
    },
    hasLeft: () => left.current,
  };
}

/**
 * Whether the person went to another page while `running` was true: with a link of the web app,
 * or with Back or Forward. It only watches, and stops nothing.
 */
export function useLeftWhile(running: boolean) {
  const left = useRef(false);

  useEffect(() => {
    if (!running) return;
    left.current = false;

    function onClick(event: MouseEvent) {
      if (openedLink(event)) left.current = true;
    }
    function onPopState() {
      left.current = true;
    }

    // Before the link's own handler, which cancels the click.
    window.addEventListener("click", onClick, true);
    window.addEventListener("popstate", onPopState);
    return () => {
      window.removeEventListener("click", onClick, true);
      window.removeEventListener("popstate", onPopState);
    };
  }, [running]);

  return () => left.current;
}

/** The link and path that a click would open in this tab, if it is another page of the web app. */
function openedLink(event: MouseEvent): { link: HTMLAnchorElement; path: string } | null {
  // A middle click, or a click with a key, opens another tab or downloads.
  if (event.button !== 0 || event.defaultPrevented) return null;
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return null;

  const link = (event.target as Element).closest("a[href]");
  if (!(link instanceof HTMLAnchorElement) || link.hasAttribute("download")) return null;
  if (link.target && link.target !== "_self") return null;

  const url = new URL(link.href);
  // Another site loads another document, which `beforeunload` covers. The same path, such as
  // a link to a field, keeps the page.
  if (url.origin !== location.origin || url.pathname === location.pathname) return null;
  return { link, path: url.pathname + url.search + url.hash };
}
