/**
 * A new item gets its own page when it is saved. This hands the answer to that page, in memory
 * only: nothing of it goes to the address or to the storage of the browser. Each kind of item
 * has its own slot.
 */
export function createHandOver<Item extends { id: string }>() {
  let kept: Item | undefined;

  return {
    keep: (item: Item) => {
      kept = item;
    },
    peek: (id: string): Item | undefined => (kept?.id === id ? kept : undefined),
    forget: () => {
      kept = undefined;
    },
  };
}
