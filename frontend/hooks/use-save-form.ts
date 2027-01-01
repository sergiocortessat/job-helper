"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import type { FieldValues, Path, UseFormReturn } from "react-hook-form";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import type { DeleteProblem, FieldProblem, Refusal, SaveProblem } from "@/lib/save-problem";

/** What `send` calls when its request ends. */
type Answers<Item> = {
  onSuccess: (item: Item) => void;
  onRefused: (refusal: Refusal) => void;
  onSettled: () => void;
};

type Options<Values extends FieldValues, Item> = {
  form: UseFormReturn<Values>;
  /** The checks made in the browser. It returns the fields they reject. */
  check: (values: Values) => FieldProblem[];
  /** Sends the request that saves `values`. */
  send: (values: Values, answers: Answers<Item>) => void;
  /** A request of `send` has no answer yet. */
  sending: boolean;
  /** Reads the saved version. A new item has none. */
  load?: () => Promise<Item>;
  /** The error code of the API when the item is gone. */
  notFoundCode: string;
  onSaved: (item: Item) => void;
  /** Receives the fields that have an error, to open what holds them. */
  onRejected: (paths: string[]) => void;
  onLoaded: (item: Item) => void;
  /** A later version of the item than the one in the form, found by checking for changes. */
  newer?: Item;
  /** The check found that the item no longer exists. */
  gone?: boolean;
  /** Something in the form is not saved. */
  dirty: boolean;
  /** The item is being deleted, or was: nothing is saved, loaded or compared. */
  locked?: boolean;
  /** Fills a form that has no changes with the later version. */
  onNewer?: (item: Item) => void;
  /** The item of a form that has no changes is gone. */
  onGone?: () => void;
};

/**
 * Saving a form, loading the saved version again after a conflict, and what to do when a check
 * finds that the saved item changed.
 */
export function useSaveForm<Values extends FieldValues, Item>(options: Options<Values, Item>) {
  const { form, check, send, sending, load, notFoundCode } = options;
  const { onSaved, onRejected, onLoaded } = options;
  const { newer, gone, dirty, onNewer, onGone, locked = false } = options;
  const [problem, setProblem] = useState<SaveProblem | null>(null);
  const [loading, setLoading] = useState(false);
  // True once a save finds that the saved item is not the one in the form, until it is loaded.
  const [outdated, setOutdated] = useState(false);
  // True after the form took a later version by itself, to tell a screen reader.
  const [updated, setUpdated] = useState(false);
  // Stops a second press that arrives before the button is drawn as disabled.
  const running = useRef(false);

  function reject({ problem, fields }: Refusal) {
    for (const { path, message } of fields) {
      form.setError(path as Path<Values>, { message });
    }
    onRejected(fields.map(({ path }) => path));
    if (problem.kind === "changed") setOutdated(true);
    setProblem(problem);
  }

  /** Shows why the item was not deleted. What is in the form stays. */
  function refuseDelete(reason: DeleteProblem) {
    form.clearErrors();
    setUpdated(false);
    if (reason.kind === "changed") setOutdated(true);
    setProblem({ kind: "deletion", reason });
  }

  function save() {
    if (running.current || locked) return;
    form.clearErrors();
    setProblem(null);
    setUpdated(false);

    // A copy of what is sent, to choose the error texts by it.
    const values = structuredClone(form.getValues());
    const failed = check(values);
    if (failed.length > 0) {
      reject({ problem: { kind: "fields", other: false }, fields: failed });
      return;
    }

    running.current = true;
    send(values, {
      onSuccess: onSaved,
      onRefused: reject,
      onSettled: () => {
        running.current = false;
      },
    });
  }

  /** Replaces what is in the form with the saved version. If it cannot be read, nothing changes. */
  async function loadSaved() {
    if (!load || running.current || locked) return;
    running.current = true;
    setLoading(true);
    setUpdated(false);
    try {
      const item = await load();
      setProblem(null);
      setOutdated(false);
      onLoaded(item);
    } catch (error) {
      const gone = (error as Partial<ErrorResponse>)?.error?.code === notFoundCode;
      setProblem(gone ? { kind: "gone" } : { kind: "changed", loadFailed: true });
    } finally {
      running.current = false;
      setLoading(false);
    }
  }

  // Nothing typed is ever replaced: a form with changes only gets a notice.
  const compare = useEffectEvent((newer: Item | undefined, gone: boolean | undefined) => {
    // The notice of a deletion stays as it is.
    if (problem?.kind === "deletion") return;
    if (gone) {
      if (!dirty) onGone?.();
      else if (problem?.kind !== "gone") setProblem({ kind: "gone", quiet: true });
    } else if (newer) {
      if (!dirty) {
        setProblem(null);
        setOutdated(false);
        setUpdated(true);
        onNewer?.(newer);
      } else if (!outdated) {
        setOutdated(true);
        setProblem({ kind: "changed", loadFailed: false, quiet: true });
      }
    }
  });
  // While a save, a load or a deletion runs nothing changes, and they are compared again when it
  // ends.
  const busy = sending || loading || locked;
  useEffect(() => {
    if (!busy) compare(newer, gone);
  }, [busy, newer, gone]);

  return {
    save,
    loadSaved,
    refuseDelete,
    problem,
    outdated,
    updated,
    clearProblem: () => setProblem(null),
    /** A save has been sent and has no answer yet. */
    sending,
    /** Nothing in the form can be changed. */
    saving: busy,
  };
}
