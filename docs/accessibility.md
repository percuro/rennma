# Accessibility

rennma aims at [WCAG 2.2](https://www.w3.org/TR/WCAG22/) level AA: usable with a keyboard alone, with a screen reader, with large text and at 320 px width.

## What is built in

- **Keyboard:** every action works without a mouse. The focus ring is 3 px wide and has a contrast of at least 3 : 1. A "Skip to content" link leads past the navigation. Tabs (administration) move with the arrow keys, Home and End.
- **Changing pages:** after a change of page the focus moves to the start of the content, as after a page load, and screen readers announce the new page's heading. The window title names the page ("Heute · rennma", also where the heading is the date).
- **Charts in words:** every column is also a sentence ("Woche 14.–20. Dezember: Rad 1:15 h, Laufen 4:05 h"); where twelve columns leave no room for their numbers, a table below has them. The sports are told apart by a legend and a fixed order, and *Other* is hatched instead of a fifth colour. The icon of a sport is decoration: its name always stands beside it.
- **The plan:** everything is done with buttons, also moving a session to another day. Planned, done, left out and missed are words; the tick is decoration. The stretches of a session are a list with their times and targets, the drawing above it is hidden.
- **State in words:** why nothing new arrives, or what Garmin does not have for an old activity, is said in text. Messages and errors are live regions.
- **Dialogs** (confirmations) are native modal dialogs: the focus stays inside, Escape closes them, and the focus returns to the button that opened them.
- **Text size:** on iPhone and iPad the text follows the system text size, because an installed web app has no browser zoom; elsewhere the browser's zoom and font size work without sideways scrolling down to 320 px.
- **Touch targets** are at least 44 px high.
- **Motion:** animations and transitions only run when the system does not ask for reduced motion.
- **Light or dark:** as the device says, or as chosen in the profile for this device.
- **Tiles:** each is a region with its title; the number or the sentence is text, the drawing beside it is hidden from screen readers or read as a sentence. One link per tile opens the details.
- **Colour:** text and controls meet the WCAG contrast minimum in the light and the dark scheme.

The rules behind this are part of the [design language](design-language.md).

## How it is checked

Automatically, for every change (see [Development](development.md)):

- `npm test` checks the colour pairs of the theme in both schemes against the contrast minimum.
- The end-to-end tests run [axe](https://github.com/dequelabs/axe-core) with the WCAG 2.2 AA rules in Chromium and in WebKit on an iPhone screen, light and dark, on every page with over a year of made-up training, an old activity without zones, the plan, a session, the form for the goal and recovery (also with little data) among it, the login page (`e2e/tests/design.spec.ts`), every tab of the administration, the profile with a key being replaced, the confirmation dialog, the pages without an account and the English interface (`e2e/tests/accessibility.spec.ts`).
- The same tests check that no page scrolls sideways at 320 px, that no labels of a chart run into each other, and that after a change of page the focus is at the content and the page is announced.

Automated tests find only part of all problems; see the known limits below.

## Known limits

- The interface is in German and English only.
- Not yet checked by hand with screen readers (VoiceOver on iPhone and macOS, NVDA on Windows); that happens before 1.0, starting with *Today* and the Garmin key in the profile.

## Reporting a problem

If something does not work for you with a keyboard, a screen reader, a magnifier or another aid, please open an issue on GitHub and name the page, the device, the browser and the aid. Problems that block use are treated like bugs.
