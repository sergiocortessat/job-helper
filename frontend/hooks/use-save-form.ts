"use client";

import { useRef, useState } from "react";
import type { FieldValues, Path, UseFormReturn } from "react-hook-form";
import type { ErrorResponse } from "@/lib/api/generated/types.gen";
import type { FieldProblem, Refusal, SaveProblem } from "@/lib/save-problem";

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
};

/** Saving a form, and loading the saved version again after a conflict. */
export function useSaveForm<Values extends FieldValues, Item>(options: Options<Values, Item>) {
  const { form, check, send, sending, load, notFoundCode } = options;
  const { onSaved, onRejected, onLoaded } = options;
  const [problem, setProblem] = useState<SaveProblem | null>(null);
  const [loading, setLoading] = useState(false);
  // True once a save finds that the saved item is not the one in the form, until it is loaded.
  const [outdated, setOutdated] = useState(false);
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

  function save() {
    if (running.current) return;
    form.clearErrors();
    setProblem(null);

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
    if (!load || running.current) return;
    running.current = true;
    setLoading(true);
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

  return {
    save,
    loadSaved,
    problem,
    outdated,
    clearProblem: () => setProblem(null),
    /** A save has been sent and has no answer yet. */
    sending,
    /** Nothing in the form can be changed. */
    saving: sending || loading,
  };
}
