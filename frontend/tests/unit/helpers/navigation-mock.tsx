// Replaces the routing of the app in the tests. `router` records what the pages asked for.
import { createElement, type ReactNode } from "react";
import { vi } from "vitest";

export const router = {
  push: vi.fn(),
  replace: vi.fn(),
  back: vi.fn(),
  forward: vi.fn(),
  refresh: vi.fn(),
  prefetch: vi.fn(),
};

export function Link({ href, children, ...props }: { href: string; children: ReactNode }) {
  return createElement("a", { href, ...props }, children);
}

export const usePathname = () => "/cvs";
export const useRouter = () => router;
