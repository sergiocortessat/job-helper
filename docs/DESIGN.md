# Design

How the web app looks and behaves. Read it before changing anything visible. Folders are in [ARCHITECTURE.md](ARCHITECTURE.md#frontend) and code rules in [STYLE.md](STYLE.md#typescript). The web app has these colours and fonts, the header, the menu, the [Profiles pages](#profiles) and the [CVs pages](#cvs). The other pages arrive with the [deliveries](ROADMAP.md#deliveries). Sizes are in px.

## What was drawn and checked

- **Drawings:** [the canvas](https://claude.ai/artifact/B68P8jGHt6iy8US6ruCWMp), page "Combined", version 1. Only its owner can open it; this document is enough without it.
- **Drawn, in light:** Jobs on desktop and on the phone, an open offer on the phone, and Profiles on desktop. All data in the drawings is fictional.
- **Not drawn:** the final layout in dark, and the CVs and Settings pages. The canvas does not draw Profiles on the phone either. The [CVs pages](#cvs) were approved from pictures on 2026-12-31. The [Profiles pages](#profiles), on the phone and in their final desktop design, were approved from pictures on 2027-01-01. The [theme button](#header-and-menu) and its menu were approved from pictures on 2027-01-01.
- **Checked:** the light design passed an automatic check of the WCAG 2.2 A and AA rules, on static HTML pictures. In the built app, the tests run that check on the CVs list, the import page, the form with errors, a dialog, "Page not found" and the open theme menu, in light and dark. On Profiles they run it, and look for sideways scrolling, on the list, the form with errors, an open list and a dialog, at 320 and 1280 in light and dark. They also test the keyboard and reflow at 320.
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

Buttons, fields, dialogs, the folding part, the file button, the choice menu, the lists, the boxes of values, the tickable choices and the tabs are in `frontend/components/ui/`. These are the rules:

1. Every button uses the shared `Button`, or its style (`buttonVariants`) when it is a link. The trigger of the folding part is not one, and neither are the remove buttons of the chips and of the Select: they belong to their components.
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
| `danger` | Surface background, border and text in the error colour | Only to confirm a loss: "Discard changes", "Delete CV" and "Delete profile" in their question |
| `header` | Filled with the header's main button colour | The main action in the header: "Import CV" |
| `header-secondary` | Surface background and the header's control border, with an icon and a name | Another action in the header: "New profile" |
| `header-icon` | 44 x 44, surface background and the header's control border, with an icon and no text | The button of the choice menu |

### Fields, dialog, folding part, file button and choice menu

- **Field:** the label is above, with an optional hint under the box in quiet text. With an error, the border is 2 px in the error colour and the error text is under the box. A long text is in a box that grows with it, where the browser can do that. The fields ask the browser not to remember them.
- **Dialog:** a surface over the backdrop, with a title, a text and its buttons. The focus starts on the first button, which loses nothing. The Escape key closes it, which also loses nothing.
- **Folding part:** a full-width button with a chevron. The inline one, such as "More filters", is only as wide as its text, with the chevron next to it. What was typed in a closed part is kept.
- **File button:** a button that opens the file window. The same file can be chosen again.
- **Choice menu:** a `header-icon` button that shows the icon of the chosen option. Its menu is under it, aligned to its right edge, 176 wide, on the surface colour with the control border and corners of 12. Each row is at least 44 high, with an icon and a name. The chosen row has a tick at its end, heavier text and the row hover colour. Choosing an option or pressing Escape closes the menu and puts the focus back on the button.

### Lists, boxes of values, choices and tabs

| Component | Look and behaviour |
| --- | --- |
| Select | A box that opens a list under it. The chosen option has a tick. A long list, such as the countries, has a box to type in that finds a name by any part of it, and says "No results" when none matches. Escape closes it and keeps the value. In a list whose value may be empty, a chosen value has a 44 x 44 button with an X before the arrow, named "Remove {value}": it puts the focus back on the box and does not open the list. A required list, such as the CV, does not have it |
| Box of free values | Each value is a chip with a remove button. Enter, a comma, a line break (also in pasted text) or leaving the box adds what is typed. In a box of company names a comma is part of the name. Backspace in an empty box removes the last value. A value that is already there is not added, and the box says so |
| Box of values from a fixed list | Chips too, chosen from a list that opens while typing. A chosen name is not offered again. Enter chooses the highlighted one, and leaving the box adds a name typed in full. Other text stays in the box, and saving is refused |
| Tickable choice | A named group of boxes, each with a tick. A ticked one is filled with the selected option colour |
| Tabs | Fully round links to sibling pages, in the header. The current one has the header's selected colours. They wrap onto more lines |

Names are searched without regard to accents, capitals or punctuation, and those that start with the typed text come first. Enter in these components never saves the form.

## Header and menu

The header holds the product name, a menu (Jobs, Profiles, CVs, Settings) and a page title that says something. The menu shows only the pages that exist and marks the current one, also on the pages under it. "Page not found" and "Something went wrong" have the same header.

- **Desktop, from 1024:** the menu is in the header, and the current page is a fully round tab.
- **Phone, below 1024:** the menu is fixed at the bottom, on the surface colour with a divider on top, with an icon and a label. The icon of the current page is on a filled shape, in the selected option colour. It stays clear of the safe area of the phone and hides no content or focused element.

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
| Profiles | A sentence that sums up the saved profile: see [Profiles](#profiles) | One tab per profile, and "New profile" | "Save profile", in the bar at the bottom |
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

The Profiles page opens the first profile. Each profile has its own page, and a new one has one too.

**Title.** On a saved profile it is a sentence made from what is saved, and typing does not change it: job titles, workplaces and places, as in "Backend Developer and Python Developer, remote or hybrid, in Europe". With three or more job titles it names the first and counts the others. With no workplace chosen, that part is left out. The places are "anywhere in the world", or the regions and then the countries by name; with four or more, two are named and the rest counted. A new profile is "New profile". The title of the browser tab never holds profile data.

**Tabs.** Under the title, one tab for each profile and the "New profile" button at the end of the row. On a new profile, "New profile" is a tab and there is no button.

| State | What shows |
| --- | --- |
| No saved CV, and no profile | "No profiles yet", then "First, save a CV" with "Import CV". No tabs |
| A saved CV, and no profile | "No profiles yet", then "Create your first profile" with "New profile" |
| First visit: loading, or an error | As on a [saved CV](#the-form), with "Try again" |
| A profile seen before | Its form at once, with the [check for changes](#checking-for-changes) |
| The profile does not exist | "This profile does not exist", and a link to Profiles. Also when a check finds that it is gone and the form has no changes |
| On a profile's page, only the list of profiles fails | The page stays, with a notice and "Try again" where the tabs would be |

**Form.** One surface with five parts divided by lines, each heading above its fields.

| Part | Fields |
| --- | --- |
| Basics | Profile name, the CV to compare with, the country you work from (optional; a list with a search box and a button that removes the chosen country) and the languages you accept |
| Job titles | One item for each title, with its synonyms, and "Add a job title" |
| Where | Regions with "Whole world", countries, and workplaces |
| Skip offers with | Words in the title, technologies, companies, the oldest offer in days, and "More filters" |
| What you want | A long text, in your words |

- **Desktop, from 1024:** two columns. Basics, Where and What you want are on the left; Job titles and Skip offers with are on the right.
- **Phone, below 1024:** one column in the order of the table. Each part folds and starts closed; a closed one shows a summary.
- **More filters** holds the words in the description, seniority, sectors and contract types. It starts closed, says how many values it holds, as in "More filters (3)", and opens for an error inside it.
- **Whole world** replaces the regions and countries: ticking it clears them, and choosing a region or a country clears it.
- A new profile starts with Europe and with no country. A help text says what a field does where its name is not enough, such as what an empty box means.
- A saved profile whose CV is not in the list keeps it, as "A CV that is not in your list".

Saving and leaving are as in [every form](#saving-and-leaving). A new profile opens its own page once it is saved, and "Discard" there goes back to Profiles. A saved profile can be [deleted](#deleting).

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

A new CV and a saved CV use the same form, one surface with these parts: the name of the CV, the contact details, the text sections, the skills, the jobs and the projects. The title of a saved CV's page is its name.

| State of a saved CV's page | What shows |
| --- | --- |
| First visit: loading, or an error | A loading text, or an error with "Try again" |
| A CV seen before | Its form at once, with the [check for changes](#checking-for-changes) |
| The CV does not exist | "This CV does not exist", and a link to the CVs. Also when a check finds that it is gone and the form has no changes |

| | Desktop, from 1024 | Phone, below 1024 |
| --- | --- | --- |
| Parts | Heading and count on the left, fields on the right | Each part folds and starts closed; a closed one shows a summary |

An item without a title is named by its number, such as "Job 1". A contact detail has no "Remove": leaving its value empty drops it on save, and an added detail then loses its name too.

A saved CV can be [deleted](#deleting).

## Forms

The CV form and the profile form share this.

### Saving and leaving

- **Bar:** fixed at the bottom, above the menu on the phone, with "Discard" and "Save CV" or "Save profile". A new item always has it; a saved one only when it has changes. The Enter key in a field does not save.
- **While saving:** both buttons are disabled and nothing in the form can be changed.
- **Saved:** "Your CV is saved." or "Your profile is saved." stays until the next change, and the focus moves to the page title.
- **Errors:** after a save, a notice above the form comes into view, takes the focus and has one link for each field in error, in the order on screen. Each field also shows its own text. A link moves the focus to its field. On the phone, every part with an error opens by itself.
- **Changed somewhere else:** the notice says so, nothing is overwritten and what was typed stays. "Load the saved version" replaces it, with no dialog. "Discard changes" after "Discard" also loads the saved version. If it cannot be loaded, what was typed stays and the notice says so.
- **Other failures:** the notice says why, and what was typed stays.
- **Dialogs:** "Discard your changes?" after "Discard", and "Leave without saving?" when leaving with unsaved changes. Both have "Keep editing" and "Discard changes". While a save is running, the second one says that the item may still be saved. Closing or reloading the tab shows the browser's own question. Back and forward cannot always be stopped: see the [limits](ARCHITECTURE.md#leaving-with-unsaved-changes).
- **Lists of items,** such as jobs or job titles: after adding, the focus goes to the new field; after removing, it stays near. "Remove" is at the top of an item on desktop and at its end on the phone.

### Deleting

- **Button:** "Delete profile" or "Delete CV", `secondary`, below the form and apart from the save bar. An item that is not saved yet has none.
- **Question:** the shared dialog, "Delete this profile?" or "Delete this CV?". It names the item by its saved name and says that it cannot be brought back. With unsaved changes it also says that they will be lost. "Cancel" comes first and has the focus; only the delete button is `danger`. "Cancel" and Escape delete nothing and put the focus back on the button that opened it.
- **While deleting:** nothing in the form can be changed, saved, discarded or deleted again, and leaving asks nothing.
- **Deleted:** a CV opens the list of CVs. A profile opens the first remaining one, or the page that says how to create one. That page says "“{name}” was deleted.", with the focus on its title, and a screen reader hears it. The message stays until the person leaves the page. If the person used a link, Back or Forward meanwhile, they are not moved.
- **Not deleted:** the shared error notice above the form says why and what was typed stays. It comes into view and takes the focus. It covers an item changed somewhere else (with "Load the saved version"), one that no longer exists, no answer (it may or may not have been deleted), a database that does not answer and any other failure.
- **CV in use:** "This CV is in use". It says that nothing was deleted and links every profile that uses the CV, which wrap onto more lines. A link asks about unsaved changes as any link does. If the names cannot be loaded, or no profile uses the CV any more, it says so and has no links.

### Checking for changes

The form of a saved item opens from the copy in memory, and the app asks for changes behind it ([how](ARCHITECTURE.md#saved-items-in-memory)). The form can be used while it does.

| State | What shows |
| --- | --- |
| A check that answers within 500 ms | Nothing |
| A longer one | "Checking for changes…" in small quiet text (14), in the gap between the header and the form. It takes no room, so nothing on the page moves |
| A later version, form without changes | The form takes it. A screen reader is told "The form now shows a newer version.", and the focus stays on the same field or button |
| A later version, form with changes | The notice of "Changed somewhere else" |
| The item is gone, form with changes | The notice that it no longer exists |
| The check failed | "The app could not check for changes. What you see may be old." and "Try again", above the form |

A notice that comes from a check does not take the focus, and a screen reader is told its heading.

**Notice with "Try again".** One shared look: a surface with a text and a `secondary` button, above what it is about. The page stays usable. It is used for a failed check and for a list of profiles that could not be loaded. "Try again" keeps the focus while it runs. When the notice of a check goes away with the focus on its button, the focus moves to the page title.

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
