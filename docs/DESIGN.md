# Design

How the web app looks and behaves. Read it before changing anything visible. Folders are in [ARCHITECTURE.md](ARCHITECTURE.md#frontend) and code rules in [STYLE.md](STYLE.md#typescript). The web app exists, but it does not have this look yet: the colours, fonts, header and pages arrive during delivery 1b of the [roadmap](ROADMAP.md#deliveries). Sizes are in px.

## What was drawn and checked

- **Drawings:** [the canvas](https://claude.ai/artifact/B68P8jGHt6iy8US6ruCWMp), page "Combined", version 1. Only its owner can open it; this document is enough without it.
- **Drawn, in light:** Jobs on desktop and on the phone, an open offer on the phone, and Profiles on desktop. All data in the drawings is fictional.
- **Not drawn:** the final layout in dark, the CVs and Settings pages, and Profiles on the phone.
- **Checked:** the light design passed an automatic check of the WCAG 2.2 A and AA rules, on static HTML pictures.
- **Not tested yet:** keyboard, zoom, reflow and screen readers. They are to be tested in the real app, page by page. Check every screen in dark when it is built.

## Colours

Each colour has a role. The values are CSS variables in one file, `frontend/app/globals.css`, used through Tailwind and shadcn/ui. No component writes a hex value. "Text on it" follows the slash.

| Role | Light | Dark |
| --- | --- | --- |
| Page ground | `#f4f4f2` | `#121216` |
| Surface: card, form, list on the phone | `#ffffff` | `#1e1e24` |
| Text | `#15151a` | `#f6f5f0` |
| Quiet text | `#5a5a64` | `#b3b2bc` |
| Divider | `#d6d6d0` | `#34343d` |
| Control border, below the header | `#83837d` | `#7a7a86` |
| Header ground | `#ffe45c` | `#121216` |
| Header text | `#15151a` | `#f6f5f0` |
| Header: control border | `#15151a` | `#7a7a86` |
| Header: selected tab and main button | `#15151a` / `#ffffff` | `#ffe45c` / `#15151a` |
| Match: highlight, strong score, reason number | `#ffe45c` / `#15151a` | `#ffe45c` / `#15151a` |
| Main action and selected option, below the header | `#15151a` / `#ffffff` | `#f6f5f0` / `#15151a` |
| Warning, and what is missing | `#8f3a00` | `#f6b777` |
| Row hover | `#e8e8e2` | `#2e2e37` |
| Chip (a typed value) | `#efefeb` | `#2e2e37` |

- Below the header, yellow means only "this matches you". For that reason a selected option, which is a ticked choice in a form such as Remote, is black in light and off-white in dark.
- The header is yellow in light and not in dark.
- A control in the header, such as the Profile selector, has the surface colour as its background and the header's control border.

## Type

Free fonts, loaded with `next/font`.

| Font | Weight | Used for |
| --- | --- | --- |
| Space Grotesk | 600-700 | Page title, headings, scores and product name |
| Inter | 400-600 | Everything else in the app |
| Source Serif 4 | 400 | Only the words of the job offer |

| Text | Desktop | Phone |
| --- | --- | --- |
| Page title | 40 | 31 |
| Title of the open offer | 32 | 25 |
| Section heading | 20 in forms, 17 in the offer | the same |
| Body | 16 | 16 |
| Offer text, line height 1.6 | 19 | 18 |
| Secondary text | 14-15 | 14-15 |

Nothing is smaller than 13. Form fields are at least 16, because iOS zooms in below that.

## Shape and space

| Element | Corner radius |
| --- | --- |
| Surface | 22 |
| Selected row | 18 |
| Control | 12 |
| Score: large / small | 16 / 12 |
| Chip | 8 |
| Tab | Fully round |

- Main buttons, fields, tabs and menu links are at least 44 high. No target is under 24 x 24.
- Content is up to 1180 wide, with a side margin of 5 % on desktop and 16 on the phone.
- No shadows, gradients, glass or decorative pictures.
- Icons come from Lucide and are never shown without a name.

## Header and menu

The header holds the product name, a menu (Jobs, Profiles, CVs, Settings) and a page title that says something. The menu shows only the pages that exist. On the phone it goes to the bottom, with an icon and a label.

| Page | Title | Also in the header | Main action |
| --- | --- | --- | --- |
| Jobs | A sentence with the result: "6 new offers, 2 of them strong" | The Profile selector, and tabs with counts (New, Saved, Applied, Interview, All) | Search now, in the header |
| Profiles | A sentence that sums up the search: "Backend and Python developer roles, remote or hybrid, anywhere in Europe" | One tab per profile, and "New profile" | Save profile, in the bar at the bottom |

On Jobs there is one main action in the header and one in the open offer: Search now and Save.

## Cards and lists

- A card is only for something that is a separate object: the open offer and the selected row.
- Offers in the list are separated by thin lines, with a soft background on hover and a visible outline with the keyboard.
- Filters and sorting look like controls and say what they do ("Sort: score").
- A long list shows about 25 items first, and more as the person goes down.

## Jobs

**List row:** the score with its word, then title, company, place, age and a warning if there is one. A Strong score has a yellow box. Good and Fair have none, and Fair is in quiet text.

**Selected row:** the surface colour as its background and a 2 px border in the text colour. It is not a selected option.

**Open offer:** title, company, place and score. Then Save, I applied, Not for me and a link to the source. Below them, the text of the offer beside two lists: "What fits", numbered, and "What is missing", with the reason. A sentence of the offer that matches is highlighted and carries the number of its reason. A sentence about something missing has a dotted underline in the warning colour.

| | Desktop, from 1024 | Phone, below 1024 |
| --- | --- | --- |
| Layout | List (about one third) beside the open offer | One thing at a time |
| Selection | The first offer, or the last one opened | The offer opens as its own page |
| Lists of reasons | Beside the text; "What fits" stays in view | Before the text |
| Offer buttons | Stay visible | Stay at the bottom |
| Scrolling | List and offer scroll separately, and the header shrinks to a thin bar | Going back returns to the same place in the list |

## Profiles

One surface, with sections divided by lines. It has two columns on desktop. On the phone the sections collapse, and a closed one shows a summary line. With unsaved changes, a bar at the bottom says "You have unsaved changes" and has Discard and Save profile.

## Every page

- It works from a width of 320, and says what changes on the phone.
- It has loading, empty, error and saved states.
- In a form with unsaved changes, Save stays visible.
- "Not for me" can be undone.
- Active filters are shown and can be cleared at once.

## Accessibility

The level is WCAG 2.2 AA.

- Text contrast is at least 4.5:1.
- Control borders reach at least 3:1, in light and dark: below the header, on the page ground, surface, row hover and chip; in the header, against the header ground.
- Everything can be used with the keyboard. Focus is a 3 px outline in the text colour, 3 px away, and a sticky bar never hides the focused element.
- Colour is never the only signal.
- Motion is short and only explains a change. With `prefers-reduced-motion` there is none.

## Check a new screen

1. Is every box a real object?
2. Does yellow only mean a match below the header?
3. Is there only one main action in each part of the screen?
4. What happens at 320, with the keyboard, when empty, while loading and with an error?

## Not decided

| What | When it is decided |
| --- | --- |
| Score limits of Strong, Good and Fair; they come from the backend | Delivery 3 |
| The status behind "Not for me" | Before delivery 2 |
| Error colour, under the contrast rules of [Accessibility](#accessibility) | Delivery 1b |
| CVs and Settings screens | Not set |
