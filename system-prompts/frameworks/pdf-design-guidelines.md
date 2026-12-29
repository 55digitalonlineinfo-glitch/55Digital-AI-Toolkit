# Client PDF design guidelines

For every renderer in scripts/ that builds a client PDF.

## Format
- A4 portrait by default: fills a phone screen and prints without scaling. Use a slide deck only for a live presentation.

## Structure
- Cover: client name, report title, period, one line saying what it is. A real photo or product shot when the client has one.
- Page 2 sums up the whole story: what it was, what was done, what it gives the client. A reader who stops there understands the report.
- One idea per page. End with next steps.

## Brand
- Colours, font and logo from the client's own website. No agency branding.

## Visuals
- Every page has one: diagram, icon cards, gauge, bar chart, real creative or screenshot. No page of plain paragraphs.
- Never an invented number. A platform logo names the platform, it never suggests endorsement.

## Readability
- Nothing under 8.5pt; body text 11pt where space allows. Tabular digits in tables.
- Numeric columns right-aligned and not wrapped; units in the column head.
- Text never touches a card edge; do not split words in captions; shorten text before shrinking the font.
- Status is a small dot plus a sentence-case word, not a filled uppercase pill.
- The cover photo is never cropped badly or blurred.

## PDF-safe CSS (each of these broke a real PDF)
- No `filter: blur()`, no outer `box-shadow` on cards, no gradient fill inside cards, no `backdrop-filter`.
- Every page is a fixed 210x297mm box.

## QA before calling it done
- Look at the real PDF pages (qa/pageN.png on macOS), not the HTML.
- Numbers on the cover equal numbers inside. No clipped, overflowing or empty pages.
