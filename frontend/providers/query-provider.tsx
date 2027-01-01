"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";

function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Show an error at once; the person decides when to try again.
        retry: false,
        // What was opened stays in memory until the tab is closed or reloaded.
        gcTime: Number.POSITIVE_INFINITY,
        // The API is on this machine, so ask even when the browser says it is offline.
        networkMode: "always",
      },
      mutations: {
        // A finished one holds what was sent and answered, a whole CV or profile. It is dropped
        // as soon as its page is gone. A running one stays, and its callbacks still run.
        gcTime: 0,
        retry: false,
        networkMode: "always",
      },
    },
  });
}

export function QueryProvider({ children }: { children: ReactNode }) {
  // One client for the life of the page.
  const [queryClient] = useState(createQueryClient);

  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}
