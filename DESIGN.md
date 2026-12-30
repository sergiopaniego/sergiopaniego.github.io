# Design rules for sergiopaniego.github.io

Our own checklist, written from reading several public design skills (Dec 2026). No code
or files from them are used.

## Order of fixes
1. Content first: does the page say what Sergio does now, with real links? A hollow
   sentence is worse than any styling problem.
2. Structure next: lists with dates, not card grids or stat tiles.
3. Visual last.

Do not swing to the "anti-AI look" either (cream + serif + grain + giant type is
becoming a template too). Every choice has to come from the content or the brief.

## Hard rules
- No invented numbers. Every figure (PRs, talks, posts) links to where it can be checked.
- No eyebrows, no uppercase or tracked labels, no 01/02/03 section numbers.
- No middle dot anywhere. No arrows glued to link text, no status dots.
- No emoji as icons or in headings. No gradients, glass, glow, cards inside cards.
- Monospace only for data (dates, numbers), never as decoration.
- Every colour and font goes through a token in `:root`. Dark mode follows `prefers-color-scheme`.
- Text contrast at least 4.5:1. Body line length around 65-75 characters.
- Visible `:focus-visible` on every link. Themed text selection. Tabular numbers on dates.
- Any motion gets a `prefers-reduced-motion` fallback. The page works without JavaScript.
- Real photos and talk covers only, compressed (no 9 MB images).
- Check the rendered page at phone and desktop width before publishing.

## How to research a detail
Open real personal sites we like and look at what they actually do. Note the source.
Copy the reason behind a choice, not how it looks.
