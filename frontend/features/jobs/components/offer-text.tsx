import { textBlocks } from "../utils/offer-text";

/** The text of an offer, which is always drawn as text and never read as HTML. */
export function OfferText({ text }: { text: string }) {
  return (
    <div className="wrap-anywhere flex flex-col gap-4 font-offer text-offer-text">
      {textBlocks(text).map((block, index) => {
        // The blocks of one text never change places.
        const key = index;
        if (block.kind === "list") {
          return (
            <ul key={key} className="list-disc pl-6">
              {block.items.map((item, position) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: two items can say the same
                <li key={position}>{item}</li>
              ))}
            </ul>
          );
        }
        return <p key={key}>{block.heading ? <strong>{block.text}</strong> : block.text}</p>;
      })}
    </div>
  );
}
