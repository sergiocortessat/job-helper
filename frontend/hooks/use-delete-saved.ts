"use client";

import { type QueryKey, useIsMutating, useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { useLeftWhile } from "@/hooks/use-leave-guard";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import type { createHandOver } from "@/lib/hand-over";
import { useRouter } from "@/lib/i18n/navigation";
import type { DeleteProblem } from "@/lib/save-problem";
import { deleteKey, forgetDeleted } from "@/lib/saved-item";

/** The version and name that the item had when the person was asked. */
export type Asked = { version: number; name: string };

type Options = {
  /** Empty for an item that is not saved: there is nothing to delete. */
  id: string;
  queryKey: QueryKey;
  listKey: QueryKey;
  /** The error code of the API when the item is gone. */
  notFoundCode: string;
  /** Sends the request. */
  request: (version: number) => Promise<unknown>;
  readProblem: (error: unknown) => DeleteProblem;
  /** The page that opens after deleting. */
  destination: "/cvs" | "/profiles";
  /** Where that page finds the name of what was deleted. */
  handOver: ReturnType<typeof createHandOver<{ id: string; name: string }>>;
};

/** Deletes a saved item and moves to the page that says so. */
export function useDeleteSaved(options: Options) {
  const { id, queryKey, listKey, notFoundCode, destination, handOver } = options;
  const client = useQueryClient();
  const router = useRouter();
  // Stops a second press that arrives before the button is drawn as disabled.
  const running = useRef(false);
  const forget = () => forgetDeleted(client, queryKey, listKey, id);

  // These callbacks also run when the person has left the page by the time of the answer.
  const mutation = useMutation({
    mutationKey: deleteKey(id),
    mutationFn: options.request,
    onSuccess: forget,
    onError: async (error) => {
      if ((error as Partial<ErrorResponse>)?.error?.code === notFoundCode) await forget();
      // It may or may not have been deleted.
      else void client.invalidateQueries({ queryKey: listKey });
    },
  });
  const hasLeft = useLeftWhile(mutation.isPending);
  // Also true on another page of this item, opened while it is being deleted.
  const deleting = useIsMutating({ mutationKey: deleteKey(id) }) > 0;

  function remove({ version, name }: Asked, onRefused: (reason: DeleteProblem) => void) {
    if (running.current) return;
    running.current = true;
    // These callbacks do not run if the person has left the page.
    mutation.mutate(version, {
      onSuccess: () => {
        // The person chose another page, which may still be loading: do not take them from it.
        if (hasLeft()) return;
        handOver.keep({ id: destination, name });
        router.replace(destination);
      },
      onError: (error) => onRefused(options.readProblem(error)),
      onSettled: () => {
        running.current = false;
      },
    });
  }

  return {
    remove,
    /** Nothing in the form can be changed: the item is being deleted, or this page deleted it. */
    busy: deleting || mutation.isSuccess,
  };
}
