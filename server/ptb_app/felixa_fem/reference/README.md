# Pattern catalogue (read-only reference)

`catalogue.json` is a copy of the PL (Pattern Library; the source files still call it FPL) catalogue: 150 named patterns with a family, a lane and the codes a reader may send.

- Source: branch `fpe`, commit `0528466`, file `server/ptb_app/felixa_patterns/catalogue.json`, SHA-256 `25129b00c8f8994138d539196e4b0734efaecaf2bebffcdb8ea785d73d3606ae`. Copied 2026-11-15 by owner decision (the Pattern Engine is no longer a second engine; the catalogue is a reference).
- Draft: the version string is `fpe-catalogue-0.3.0-draft-full`. Every `judged` value is a proposal only the owner can confirm. Names and families are labels.
- Do not edit this copy. A new catalogue version is copied over it with a new hash noted here.
- FEM may read `name`, `family` and `id` to label a mark. It never reads strength, aimed_at, danger or in_ladder to change a stage or a mark.
- Self-harm is not covered by any row and FEM has no detector for it.
