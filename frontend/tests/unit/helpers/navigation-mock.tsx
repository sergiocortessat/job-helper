// Replaces the routing of the app in the tests. `router` records what the pages asked for.
import { createElement, type MouseEvent, type ReactNode } from "react";
import { vi } from "vitest";

export const router = {
  push: vi.fn(),
  replace: vi.fn(),
  back: vi.fn(),
  forward: vi.fn(),
  refresh: vi.fn(),
  prefetch: vi.fn(),
};

type LinkProps = { href: string; children: ReactNode; onNavigate?: () => void };

export function Link({ href, children, onNavigate, ...props }: LinkProps) {
  // Like Next.js: a plain click that nothing cancelled opens the page in the web app.
  function onClick(event: MouseEvent) {
    if (event.defaultPrevented || event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    onNavigate?.();
    router.push(href);
  }
  return createElement("a", { href, ...props, onClick }, children);
}

export const usePathname = () => "/cvs";
export const useRouter = () => router;
