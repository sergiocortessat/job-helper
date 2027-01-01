# Design

How the web app looks and behaves. Read it before changing anything visible. Folders are in [ARCHITECTURE.md](ARCHITECTURE.md#frontend) and code rules in [STYLE.md](STYLE.md#typescript). The web app has these colours and fonts, the header, the menu and the [CVs pages](#cvs). The other pages arrive with the [deliveries](ROADMAP.md#deliveries). Sizes are in px.

## What was drawn and checked

- **Drawings:** [the canvas](https://claude.ai/artifact/B68P8jGHt6iy8US6ruCWMp), page "Combined", version 1. Only its owner can open it; this document is enough without it.
- **Drawn, in light:** Jobs on desktop and on the phone, an open offer on the phone, and Profiles on desktop. All data in the drawings is fictional.
- **Not drawn:** the final layout in dark, the CVs and Settings pages, and Profiles on the phone. The [CVs pages](#cvs) were approved from pictures on 2026-12-31, and the canvas has no drawing of them. The [theme button](#header-and-menu) and its menu were approved from pictures on 2027-01-01.
- **Checked:** the light design passed an automatic check of the WCAG 2.2 A and AA rules, on static HTML pictures. In the built app, the tests run that check on the CVs list, the import page, the form with errors, a dialog, "Page not found" and the open theme menu, in light and dark. They also test the keyboard and reflow at 320.
- **Not tested yet:** a screen reader, zoom, Safari, Firefox, a real phone and its on-screen keyboard. Test each new page in the real app, and check it in dark.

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
| Error, and confirming a loss | `#b3261e` | `#ffb4ab` |
| Row hover | `#e8e8e2` | `#2e2e37` |
| Chip (a typed value) | `#efefeb` | `#2e2e37` |
| Backdrop, behind a dialog | black at half opacity | the same |

- Below the header, yellow means only "this matches you". For that reason a selected option, which is a ticked choice in a form such as Remote, is black in light and off-white in dark.
- Red, the error colour, is only for errors and for confirming a loss.
- An error always has text, not only the error colour.
- The person chooses System, Light or Dark with the [theme button](#header-and-menu). System is the default and follows the system setting, also when it changes while the page is open.
- The header is yellow in light and not in dark. In dark, a divider line separates it from the page.
- A control in the header, such as the Profile selector, has the surface colour as its background and the header's control border.

## Type

Free fonts, loaded with `next/font`: it downloads them when the web app is built, and the web app serves the files itself. Source Serif 4 is not loaded until there is offer text to show.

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

- Buttons, fields, tabs and menu links are at least 44 high. No target is under 24 x 24.
- Content is up to 1180 wide, with a side margin of 5 % on desktop and 16 on the phone.
- No shadows, gradients, glass or decorative pictures.
- Icons come from Lucide and are never shown without a name. A button that shows only an icon has an accessible name.

## Shared components

Buttons, fields, dialogs, the folding part, the file button and the choice menu are in `frontend/components/ui/`. These are the rules:

1. Every button uses the shared `Button`, or its style (`buttonVariants`) when it is a link. The trigger of the folding part is not one: it belongs to that component.
2. A page only places it, for example with space around it or full width on the phone. It never changes its padding, height, colour, corners or text size.
3. A new look, such as "Cancel" or "Delete", is added once to the shared button as a named variant, and written in the table below.
4. The same applies to fields, dialogs and every other component in `components/ui/`.

`frontend/tests/unit/design-system.test.ts` checks these rules. It fails when a file outside `components/ui/` draws its own button, field or dialog, imports Base UI, or changes the look of a shared component. It reads `app/`, `features/`, `components/layout/`, `components/shared/` and `providers/`. It cannot see every way of doing it: the top of the file lists what it misses, so the rules still count there.

### Buttons

Every variant has the same height, corners (12) and keyboard outline. A disabled one is the same button at half opacity.

| Variant | Look | Used for |
| --- | --- | --- |
| `primary` (default) | Filled with the main action colour | The main action: "Save CV", "Choose a file", "Try again" |
| `secondary` | Surface background and control border | Other actions, such as "Discard", "Add a job" and every "Remove" |
| `danger` | Surface background, border and text in the error colour | Only to confirm a loss: "Discard changes" |
| `header` | Filled with the header's main button colour | The main action in the header: "Import CV" |
| `header-icon` | 44 x 44, surface background and the header's control border, with an icon and no text | The button of the choice menu |

### Fields, dialog, folding part, file button and choice menu

- **Field:** the label is above, with an optional hint under the box in quiet text. With an error, the border is 2 px in the error colour and the error text is under the box. A long text is in a box that grows with it, where the browser can do that. The fields ask the browser not to remember them.
- **Dialog:** a surface over the backdrop, with a title, a text and its buttons. The focus starts on the first button, which loses nothing. The Escape key closes it, which also loses nothing.
- **Folding part:** a full-width button with a chevron. What was typed in a closed part is kept.
- **File button:** a button that opens the file window. The same file can be chosen again.
- **Choice menu:** a `header-icon` button that shows the icon of the chosen option. Its menu is under it, aligned to its right edge, 176 wide, on the surface colour with the control border and corners of 12. Each row is at least 44 high, with an icon and a name. The chosen row has a tick at its end, heavier text and the row hover colour. Choosing an option or pressing Escape closes the menu and puts the focus back on the button.

## Header and menu

The header holds the product name, a menu (Jobs, Profiles, CVs, Settings) and a page title that says something. The menu shows only the pages that exist and marks the current one, also on the pages under it. "Page not found" and "Something went wrong" have the same header.

- **Desktop, from 1024:** the menu is in the header, and the current page is a fully round tab.
- **Phone, below 1024:** the menu is fixed at the bottom, on the surface colour with a divider on top, with an icon and a label. It stays clear of the safe area of the phone and hides no content or focused element.

**Theme button.** It is at the end of the first header line, on desktop and on the phone. It is a [choice menu](#fields-dialog-folding-part-file-button-and-choice-menu) with three options: System (`SunMoon`), Light (`Sun`) and Dark (`Moon`).

- Its accessible name says the choice, as in "Theme: System".
- A choice changes the page at once, without a reload, and what was typed in a form stays.
- The choice is kept in this browser only. If the browser does not let the app save it, it lasts until the page is loaded again.
- After a reload the chosen colours are there from the first paint. The button shows System until the code of the app has run.
- Another tab that is already open changes only when it is loaded again.
- `frontend/tests/e2e/theme.spec.ts` checks the reload without a flash, the live system setting, the keyboard, unsaved text, and the open menu at 320 and 1280 in light and dark.

| Page | Title | Also in the header | Main action |
| --- | --- | --- | --- |
| Jobs | A sentence with the result: "6 new offers, 2 of them strong" | The Profile selector, and tabs with counts (New, Saved, Applied, Interview, All) | Search now, in the header |
| Profiles | A sentence that sums up the search: "Backend and Python developer roles, remote or hybrid, anywhere in Europe" | One tab per profile, and "New profile" | Save profile, in the bar at the bottom |
| CVs | The number of saved CVs: "2 saved CVs" | "Import CV" | "Import CV", in the header; "Try again" after an error |
| Import a CV, and a saved CV | See [CVs](#cvs) | Nothing | "Choose a file", then "Save CV" in the bar at the bottom |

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

## CVs

### List

One surface with the saved CVs, in the order of their names, separated by thin lines. A row has the name and the date of its last change ("Updated 30 December 2026"), in the time zone of the browser. The date is on the right on desktop and under the name on the phone. Each row is a link to its CV, with the row hover colour. "Import CV" is in the header.

The title is "No saved CVs yet" when there are none, and "Your CVs" while loading and after an error.

| State | Inside the surface |
| --- | --- |
| Loading | "Loading your CVs…" and two grey bars that do not move |
| Empty | "There is nothing here yet" and "The CVs you save appear in this list.", with no button |
| Error | A heading in the error colour, a text and "Try again". The API does not answer (also after 10 seconds with no answer), the database does not answer, or another error |

A screen reader is told the loading, result, empty and error texts. "Try again" keeps the focus while it runs, and after it works the focus moves to the page title.

### Import a CV

The person chooses a `.md` file, or starts with an empty form. The file only fills the form: it is not kept, and nothing is saved until "Save CV". While the file is read, the page says so and both buttons are disabled. A file that cannot be read is explained above "Choose a file", with its name. Once the form is on screen, the title is "Review your CV" for a file and "New CV" for an empty form.

### The form

A new CV and a saved CV use the same form, one surface with these parts: the name of the CV, the contact details, the text sections, the skills, the jobs and the projects. The title of a saved CV's page is its name. That page also has loading, "does not exist" and error states.

| | Desktop, from 1024 | Phone, below 1024 |
| --- | --- | --- |
| Parts | Heading and count on the left, fields on the right | Each part folds and starts closed; a closed one shows a summary |
| "Remove" of a section, group, job or project | At the top of the item | At the end of the item |

An item without a title is named by its number, such as "Job 1". A contact detail has no "Remove": leaving its value empty drops it on save, and an added detail then loses its name too. After adding, the focus goes to the new field; after removing, it stays near.

### Saving and leaving

- **Bar:** fixed at the bottom, above the menu on the phone, with "Discard" and "Save CV". A new CV always has it; a saved CV only when it has changes. The Enter key in a field does not save.
- **While saving:** both buttons are disabled and nothing in the form can be changed.
- **Saved:** "Your CV is saved." stays until the next change, and the focus moves to the page title.
- **Errors:** a notice above the form takes the focus and has one link for each field in error. Each field also shows its own text. A link moves the focus to its field. On the phone, every part with an error opens by itself.
- **Changed somewhere else:** the notice says so, nothing is overwritten and what was typed stays. "Load the saved version" replaces it, with no dialog. "Discard changes" after "Discard" also loads the saved version. If it cannot be loaded, what was typed stays and the notice says so.
- **Other failures:** the notice says why, and what was typed stays.
- **Dialogs:** "Discard your changes?" after "Discard", and "Leave without saving?" when leaving with unsaved changes. Both have "Keep editing" and "Discard changes". While a save is running, the second one says that the CV may still be saved. Closing or reloading the tab shows the browser's own question. Back and forward cannot always be stopped: see the [limits](ARCHITECTURE.md#leaving-with-unsaved-changes).

A CV cannot be deleted from the web app yet.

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
| The Settings screen | Not set |
