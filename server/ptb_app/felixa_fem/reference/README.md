# Pattern catalogue (read-only reference)

`catalogue.json` is a copy of the PL (Pattern Library; the source files still call it FPL) catalogue: 154 named patterns with a family, a lane and the codes a reader may send.

- Source: branch `fpe`, commit `37c581e`, file `server/ptb_app/felixa_patterns/catalogue.json`, SHA-256 `ea83354797c01fe2c015add57007fb3c458c0d34e587a3e8fbb8994131657789`. Copied 2026-11-15 by owner decision (the Pattern Engine is no longer a second engine; the catalogue is a reference).
- Draft: the version string is `fpe-catalogue-0.3.1-draft-full`. Every `judged` value is a proposal only the owner can confirm. Names and families are labels.
- Do not edit this copy. A new catalogue version is copied over it with a new hash noted here.
- FEM may read `name`, `family` and `id` to label a mark. It never reads strength, aimed_at, danger or in_ladder to change a stage or a mark.
- Self-harm is not covered by any row and FEM has no detector for it.
