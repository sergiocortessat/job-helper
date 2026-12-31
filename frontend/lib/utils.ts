import { createCn } from "cn/config";

// `cn` takes an unknown `text-*` class for a colour and would drop the real colour next to it.
// So it needs the names of our own text sizes and radii, the ones in app/globals.css.
export const cn = createCn({
  extend: {
    theme: {
      text: ["page-title", "offer-title", "form-heading", "offer-heading", "offer-text"],
      radius: ["surface", "row", "control", "score-large", "score-small", "chip"],
    },
  },
});
