# Rules for every chat that works in this repository

## The owner's rules (for every screen, document and text)
- **One click, one row.** Each action is one tap. Each item or set of actions takes one row.
- **No empty space.** Nothing that carries no meaning.
- **Elegant and easy to understand.** Short labels; longer explanation only behind an "i".
- **Never the same information twice on the same page**, unless the owner says otherwise.
- **Buttons and graphs are 3D and slick.**
- **Every text reads as the final production version.** Notes and wording never say what was changed, added or removed, or what will be.
- **No version numbers and no file names** in notes or wording.

## Keep GitHub Actions minutes low (this repository is private, minutes cost money)
The owner pays for minutes beyond the plan's free allowance and has set a monthly spending cap. When the cap is reached, CI stops for everybody.

- Run the tests on your own machine before you push. Do not use CI as your test runner.
  - Master: `cd owner-dashboard && for f in tests/test_*.py; do python3 -W ignore -m unittest $f; done` (or `python3 -m pytest -q tests`).
  - Engine: the files listed in `.github/workflows/ci.yml`.
  - App and site checks: `hermit-app/checks/*.js` and `site/*_check.js` (Playwright, they never run in CI).
- Push in batches: commit locally as often as you like, push when a piece of work is finished, not after every small edit.
- One pull request per piece of work. Do not open duplicate or throw-away pull requests.
- The Research Lab has its own check (`.github/workflows/research.yml`): lab and training changes run only the research tests. The full check runs on pull requests that touch anything else in `owner-dashboard/`, `engine/` or the workflow, and once per merge. Branch pushes without a pull request start no run. Documents, the website and the app alone start no run, so check those locally.
- Older runs of the same branch are cancelled automatically. Do not re-run a failed job more than once, and never re-run to "see if it passes": read the failure first.
- Merge `main` into your branch to pick up this workflow if your branch still has the old one (the old one ran twice per push).
- If a run fails with "payments have failed or your spending limit needs to be increased", it is billing, not your code: tell the owner and stop pushing. Do not retry.

## Design rules (the owner's standing request, 25 Dec 2026)
Apply these to every screen you add or change, in Hermit and in Phantom:
- **No empty space.** No ornaments, dividers or padding that carry nothing. Keep controls close together.
- **One row.** One thing takes one row: a list item, a set of choices, a set of actions. No stacked boxes.
- **One click.** Each choice is one tap. A step that deletes something asks once, inside the same row.
- **Calm.** Small flat buttons, no decoration that distracts. Next sits on the right, Back on the left, and Next blinks when the step is ready.
- **One colour and one font per app.** Use the app's own palette and its own font on every control, including links and headings. In Hermit a main or chosen button is bright gold-orange (`#f7a21b`, dark lettering), never black. A design picture or mock never overrides these rules.
- **No pink, no blue** (nor purple), anywhere except third-party logos. A design change is made in both apps, Hermit and Phantom.
- No explanatory text in the app where a label is enough.
- Keep every option and function, and never change what the analysis receives for a design change.
- Work one page, one step at a time. Each time, tell the owner about any function that is missing and must be added (including what one app has and the other lacks). Do not add it without asking.
- Check it at phone size (390px wide) before showing it, and publish only when the owner asks.

## The owner's standing rules for every screen and every reply (27 Dec 2026)
- Match the owner's style: one tap, one row, no empty space, elegant and easy to understand.
- Never show the same information twice on one page, unless the owner asks for it.
- Buttons and graphs are slick and 3D. Parts of one row are set apart by a thin frame or by colour.
- A control with an icon carries no text. Its name shows as tiny text on hover.
- Fold marks are tiny, slim and almost invisible.
- Text inside the product, documents and notes describes it as the finished, production-ready version. Never mention what was added, changed, removed or planned.
- Never include version numbers or file names in what the owner reads.
