# Felixa ecosystem: functional status report (2026-12-08)

> **Update, later on 2026-12-08:** PR #129 (Training Lab phase 0) was merged into `hermit-master` as `0e59b0d` and Railway deployed it (SUCCESS 19:50:37Z, Master `/healthz` 200). The journey re-run on `0e59b0d` is unchanged (60 pass, 8 fail). A trial merge of `hermit-master` into `main` now conflicts in 26 files (it was 22): `hermit-master` is 260 commits ahead, `main` 23. Everything below that says "deployed `cd9f0ec`" now means `0e59b0d` with the same licence behaviour. The safety library is 33 files in 2 subfolders (25 top-level entries), all identical in both repos.

Read-only audit. No architecture was changed, nothing was pushed, no live customer data was written or read. Every claim below says how it was established.
Status words: **VERIFIED FUNCTIONAL**, **PARTIALLY FUNCTIONAL**, **IMPLEMENTED BUT UNTESTED**, **DISCONNECTED**, **SIMULATED**, **MISSING**, **UNVERIFIED**.

## 0. The five facts that matter most

1. **The deployed Master has no product dimension.** One licence per organisation, no Hermit / Phantom / both. A Hermit code opens Phantom, and a Phantom-approved device downloads the Hermit app file (tested, section 3). The product-aware licence exists, and works, but only on `main`, which is **not deployed**.
2. **`main` and `hermit-master` have diverged.** `hermit-master` (deployed) is 257 commits ahead of `main`; `main` is 23 ahead of it. A trial merge conflicts in 22 files (licensing, store, server, engine_connector, contribute, the Hermit app, the Master pages). The product work, the "Waiting for setup" approval gate, lost-code reissue and the Training Lab engine chooser live only on `main`. The website, Master-under-/master, Resend mail and logos live only on `hermit-master`.
3. **The Hermit–Phantom merge has not happened at the behavioural level.** The Dec 8 branches (`claude/phantom-sealed-copy` → `-bridge` → `-family` → `-master-approval`, PRs #122, #123, #125, #128, all draft) run Phantom's unchanged code in a subprocess and let Hermit's AI reader answer its model calls. The two engines still keep separate taxonomies, separate outputs and separate rules. Those branches are unmerged, undeployed, and the Railway image would not even contain the Phantom code (`Dockerfile` copies only `engine/server`).
4. **No money moves anywhere.** No payment processor exists in code. Payments are entries typed in by the owner into a ledger. Auto-charging, per-function paid periods and report purchase are a design document only (PR #127).
5. **Phantom is live on Railway but unreachable by customers.** Service healthy (deployed `58d69cd`, Phantom `main`), but its only allowed host `phantom.felixahealth.com` has no DNS record. The Mac→Railway Ollama link has failed on every self-test in the last 500 log lines (182 failures, 0 successes).

## 1. What was inspected

| Thing | Finding |
|---|---|
| Hermit repo `FelixaHealth/Felixa-Hermit` | 141 branches. Local checkout was `hermit-master` at `18920a2`; I fast-forwarded it to `origin/hermit-master` `cd9f0ec` (the commit that is deployed). Nothing else changed. |
| Phantom repo `FelixaHealth/Felixa-Phantom` | Cloned read-only to a scratch folder. `main` = `58d69cd` = what Railway runs. 13 branches, 1 open draft PR (#20, deploy checklist). |
| Railway (CLI, read-only) | 3 relevant projects. **Hermit Master**: service "Felixa Master", `hermit-master@cd9f0ec`, domains `master.` and `app.felixahealth.com`. **Hermit App**: service "Felixa-Hermit", same commit, `HERMIT_ROLE=website`, `www.felixahealth.com`. **Phantom**: `Felixa-Phantom`, `main@58d69cd`, only a `*.up.railway.app` domain. All SUCCESS. |
| Live HTTP (GET only) | `master.` and `www…/master` `/healthz` 200; `/api/license/config` → licensing **on**, **self-signup on**, trial 14 days, "Charges are invoiced by hand". `app.` 302 to login. `www…/phantom/` 200 (marketing page). `phantom.felixahealth.com` does not resolve. |
| Live database | **Not read.** `railway ssh` needs an SSH key on your account and I did not create one. Live counts of organisations, requests, uses and payments are UNVERIFIED. |
| Tests run here | Master (`hermit-master`): about 556 tests ran across 32 files. 4 files fail for environment or staleness, none for a functional reason: 2 stale assertions (the Ollama advice wording changed), `test_zpasskey` needs the `cryptography` package, `test_ai_routing` is a check script that needs a live Ollama. Hermit engine CI subset: **1,142 pass**. Phantom licence, measures, tracks, safety, incidents, flags: 356 pass in a first run that stopped at the first failure; `test_safety.py` fails one test per run, a different one each time ("no such table: communication_units": state left between tests). Draft PR #20 carries a test fix for it. Integration branches: sealed, bridge, family tests **19 pass** (with Phantom's own fake model: they test plumbing, the numbers mean nothing). |
| CI on GitHub | The last `hermit-master` runs fail in 3 seconds: *"recent account payments have failed or your spending limit needs to be increased"*. That is billing, not code. |
| Journey test | Section 3. Local throwaway Master, temp database, no network, no mail sent, no charges. |

## 2. Felixa Master: does it control access, or only show a dashboard?

Answer: it **controls** access at four server-side chokepoints, and everything else is advisory. But the controls are per organisation, not per product, on the deployed code.

Server-side chokepoints (all exercised in the journey test): `GET /api/license/app` (the Hermit app file is refused with 402 when locked), `POST /api/license/use` (402 when locked or over a cap), device tokens (revoked → 401), and the gateway at `app.felixahealth.com` (`store.access`: paused, trial ended, cost cap).
Advisory only: the Hermit app's own licence script says of itself *"it can never stop the app from working"*. Once the file is in the browser, nothing server-side stops an analysis unless the engine call goes through the gateway.

| Function you listed | Status | Evidence and gap |
|---|---|---|
| Organisations | **VERIFIED FUNCTIONAL** | `store.add_org` (`store.py:245`), `licensing._new_org`; created by approval and by self-signup in the journey test. |
| Individual users | **PARTIALLY FUNCTIONAL** | Customer-side users exist only as organisation members (`memberships`, roles `admin` / `viewer`, invites, passkeys). An individual with no organisation does not exist. A device is identified by a token, not a person. |
| Registration and authentication | **PARTIALLY FUNCTIONAL** | Owner and member sign-in (password, optional authenticator code, passkey): covered by tests. Customer apps authenticate by access code → device token (`licensing.activate`, `:465`). The Hermit gateway is "a pilot lock, not a system of accounts" (its own docstring). |
| Access requests and approvals | **VERIFIED FUNCTIONAL (local)** | `request_access` (`:507`) → owner sees it → `_admin_decide` (`:800`) → 12-character code, valid 14 days, mailed → customer polls and gets it. 3 of 3 journeys pass. Live volume UNVERIFIED. **Bypass:** live `self_signup` is ON, so a person can create an organisation and a trial with no approval (`licensing.signup`, `:428`, 5 per hour per address). |
| Free trials, expiry, extension | **VERIFIED FUNCTIONAL (local)** | 14-day trial at activation; `extend_trial_days`; expiry blocks use (402 `payment_overdue`) and stops the app file. Caveat: two trial clocks on `hermit-master`: `licenses.trial_ends` (14 days) and `orgs.trial_end` (`store.TRIAL_DAYS = 28`), used by the gateway. Branch `claude/phantom-master-approval` unifies them at 14. |
| Payments and subscriptions | **SIMULATED (by hand)** | `_admin_ledger` (`:771`): append-only ledger; a "payment" with `extend_paid_days` moves `paid_until`. Works (tested). No processor, no card, no recurring charge, no invoice generation. Design only: `docs/BILLING_DESIGN.md` on PR #127. |
| Product-specific licensing and permissions | **MISSING (deployed) / VERIFIED FUNCTIONAL (main, undeployed)** | Deployed: `licenses.app` only changes the look of the e-mails. On `main`: `licenses.product`, per-product feature lists, per-product engine list, a code of one product is refused by the other (`licensing.activate`, main `:671`). Journey on `main`: 67 of 68 pass. |
| Access to Hermit, Phantom or both | **MISSING** | No "both" on any line. On `main` one organisation has one product, so a customer wanting both needs two organisations. The Dec 8 branch adds `product_on(org, hermit\|phantom)` as add-on switches (`store.py`, branch `claude/phantom-master-approval`), enforced only in the gateway path, not in the licence the Phantom app uses. |
| Usage monitoring and limits | **PARTIALLY FUNCTIONAL** | Three unconnected counters: `lic_use` (analyses per week, month, year, enforced), `usage` (reads and AI cost per organisation, drives the cost cap in the gateway), `events` (anonymous pings). Caps verified locally. No live evidence. Phantom calls `licence.use` after an analysis (`app.py:1984`) but only against a fake Master in its tests. |
| Customer administration | **IMPLEMENTED BUT UNTESTED** | Owner pages exist (`licences.html/.js`, organisation panel, members, invites, sources). The routes behind them pass; I did not click through the screens. |
| Cancellation and access revocation | **PARTIALLY FUNCTIONAL** | The owner can suspend, end the dates, or revoke one device (all verified: state `locked`, device 401). There is no customer "cancel subscription", no recurring subscription object to cancel, no refund path. `main` adds organisation removal requests. |

## 3. The customer journey (tested locally, not live)

Method: `owner-dashboard` code started in-process with a temp database, mail off, clock controllable, real HTTP routes (script: `…/scratchpad/journey/journey.py`). Run three times: request as Hermit, request as Phantom with `product: phantom` at activation, and "combined" (no product given). Then cross-product checks. Run on three code lines.

| Step | `hermit-master` (deployed) | `main` (product-aware, undeployed) | `phantom-master-approval` (undeployed) |
|---|---|---|---|
| 1 Customer requests access | pass | pass | pass |
| 2 Master receives, owner sees it | pass | pass | pass |
| 3 Administrator approves, code released | pass | pass (needs a "setup" object, else it is held) | pass |
| 4 Trial begins on activation | pass (14 days) | pass | pass |
| 4b Answer says which product | **fail** (no `product`, no `engine` field) | pass | **fail** |
| 5 Device status; app file served | pass | pass | pass |
| 6 Usage recorded; same ref counted once; weekly cap returns 402 | pass | pass | pass |
| 7 "Purchase": owner records a payment, `paid_until` +30 days | pass (manual) | pass (manual) | pass (manual) |
| 8 Master updates permissions (state `active`) | pass | pass | pass |
| 9 Customer continues using | pass | pass | pass |
| 10a Paid period ends → 402, app file refused | pass | pass | pass |
| 10b Renewal restores access | pass | pass | pass |
| 10c Cancellation (owner ends dates by hand) / 10d suspend / 10e revoke device | pass | pass | pass |
| X1 A Hermit-approved code activates Phantom | **fail: accepted (200)** | pass: refused (404) | **fail: accepted** |
| X2 A Phantom-approved device downloads the Hermit app file | **fail: allowed** | **fail: allowed** | **fail: allowed** |
| Totals | 60 pass, 8 fail | 67 pass, 1 fail | 60 pass, 8 fail |

Reading the result: the **licence lifecycle works end to end** (request → approve → trial → use → pay → renew → expire → cancel → revoke) for any one product. What does not exist is the **product boundary** on the deployed code, a **"both" licence** anywhere, and **real payment**. "Combined access" is the same journey as Hermit; nothing distinguishes it.
What I could not test: the Phantom app talking to a real Master (Phantom's tests use a fake one that already returns `product` and `engine`, fields the deployed Master never sends, so live Phantom accepts anything: `app.py:361` allows a missing product); the Hermit app file's own client script in a browser; any live POST (that would create a real request and e-mail you); the AI reading itself.

## 4. Hermit and Phantom: what is actually shared

| Layer | Shared? | Evidence |
|---|---|---|
| Behavioural engines | **No.** | Hermit: `felixa_fem` (FEM, DEM), `felixa_safety` (TEM, High Risk), `hermit_reader`, `tension_ai`, `pattern_detect`, `verify`. Phantom: a 13-tone rater (`analysis.py`), measures and badges, `incidents.py`, `deescalation.py`, its own High Risk page, Vibe Check. Phantom has no FEM or DEM; Hermit has no 13-tone rater (`git grep Judgmental` finds nothing in `engine/server`). |
| The 13 behavioural attributes | **No.** | Phantom: Polite, Funny, Empathetic, Encouraging, Ignorant, Egocentric, Neurotic, Sarcastic, Agitated, Aggressive, Rude, Disrespectful, Judgmental (0 to 3). Hermit uses stages S0 to S4, marks T, I, E, B, D, Toxic levels, patterns. Only a bridge of names exists: `tension_ai.py:17` reuses five of the thirteen (Neurotic, Agitated, Sarcasm, Ignorant, Ego-centric) as tension signals TS-01 to TS-05 plus a new one. The Training Lab taxonomy file (`taxonomy/felixa_taxonomy.json`, phase 0) contains none of the 13. |
| Definitions and taxonomy | **No.** | Two sources: Hermit's prompt and definitions in `engine/server/ptb_app`, `docs/REACTION_TAXONOMY.md`, `docs/MARKS_DEFINITIONS_v2_DRAFT.md`; Phantom's rater prompt in `analysis.py` and `MEASURES.md`. |
| Escalation and de-escalation | **Different methods, same words.** | Hermit: FEM stage track and DEM rung ladder from marked messages. Phantom: "Heated language" from tone ratings ≥ 2, incident detection, de-escalation as "tone families before and after". Phantom's *Conflict, Empathy, Passive-aggressive* use Hermit's code (below). |
| Pattern libraries | **No.** | Hermit: `patterns.py` + `pattern_detect.py` (1,694 lines), 304-pattern registry (93 definition only). Phantom: none; it has alerts and badges (`measures.py`). |
| Contextual analysis | **No.** | Hermit: windowed reader, `verify.py`. Phantom: `context_rules.py` word rules. |
| AI models and readers | **Yes, only on the unmerged bridge.** | `phantom_bridge.sync_call` lets Hermit's callers (Ollama, Anthropic, OpenAI, Claude login) answer Phantom's calls. Live Phantom still reads with its own Ollama setting. |
| Data structures and APIs | **No.** | Results are nested side by side (`result["phantom"]` next to Hermit's fields) with no common schema; the engine accepts `engine.family` only on the draft branch. |
| Customer accounts and permissions | **No (deployed).** | Section 2. |
| Code copied between repos | **Yes, duplicated, currently identical.** | `felixa_safety/` (25 files): 0 differences between repos. `felixa_tracks/tracks.py` and `tracks_ai.py`: byte-identical to Hermit's. Phantom's own note: *"When Hermit changes a definition or a word rule, copy the two files again."* No mechanism enforces that. |

**Where the merger has occurred:** at the **interface/brand level** (one Master menu, shared website and downloads, shared mail layout). At the **backend level**, only as a draft: a process bridge and an engine-family switch (19 tests, unmerged). At the **behavioural-intelligence level: not at all.**

**Duplicated, conflicting or disconnected:**
- Two licence systems inside Master (`licenses`, used by installed apps; `orgs.status/trial_end` + `addons`, used by the gateway) and a third in Phantom's own `licence.py`, kept consistent only through `_sync_org_status`, which runs when a status is read.
- Two trial lengths (14 and 28), unified only on a draft branch.
- Two Master lines (`main`, `hermit-master`) with 22 conflicting files.
- Two copies of TEM/High Risk and of Conflict/Empathy/Passive-aggressive code.
- Two High Risk implementations (Hermit's `felixa_safety` plus Phantom's `high_risk.py` listing 45 behaviours in 9 categories on top of the same module).
- Two Training Lab lines: `training-lab/phase0` (on `hermit-master`: model registry, data-rights quarantine, Mac agent) and `main` (Phantom engine chooser, shared judgements); neither contains the other.
- Phantom (live) expects `product` and `engine` from Master; deployed Master does not send them.
- Wording drift: Phantom's own `FakeMaster` test double encodes a contract the real Master does not honour.

## 5. Training Lab: how the integrated intelligence should connect

What exists. Teach/Play/Rate chats; raters and pools; answer history; the Mac pipeline (`accuracy/train_on_mac`: curriculum, `run_pipeline.py`, `gate.py`, `publish_model.py`); a model registry where the Mac proposes and the owner approves per product and task, with a commercial-data-rights check and rollback (`models_registry.py`, `training-lab/phase0`); on `main`, an engine chooser and items that carry `trains: ["hermit","phantom"]`. What is **missing**: any human gold label. `rater_sheet.csv` and `rater_sheet2.csv` are empty. All numbers are silver (labelled by Claude) on made-up chats; the first tuned 14B model did **not** beat the base model (`results_14b_silver_v1_2026-11-29.md`); E (conflict point) is 0.00 for every local reader; High Risk has no test chats.

**What needs training (statistical judgement):**
- The per-message reader's reading of T (tension), I (incident), E (first conflict message), tone strength, banter versus attack, sarcasm, slow escalation.
- Phantom's 13 tone ratings, once Hermit's reader answers them (today the same reader would be asked a different question).
- Conflict, Empathy and Passive-aggressive (shared definitions, already one codebase).
- The "should a person look at this" ranking (active learning) and abstention.

**What must stay deterministic:**
- High Risk floor and TEM lexicon. A model never lowers a High Risk finding (your own rule, `FINETUNE_STRATEGY.md` item 4).
- Stage arithmetic in FEM and DEM given marks; escalation and de-escalation rules, thresholds, health score, badges, alerts, level words (Phantom `measures.py`), pattern detectors, `verify.py` checks, masking and pseudonymisation.
- Licence and entitlement logic.

**What can share trained models:**
- One per-message reader for both products, if the 13 tones become a layer of the same output schema (Hermit's closed-list layers already work that way, `hermit_reader.prompt_sizes`). One reader model per task (`hermit_reader`), approved per product through the registry, which already allows this.
- Marks models (`task=marks`) stay separate: they read a whole chat and must never serve the per-message reader (enforced in `models_registry`).

**Can be finalised now (independent of the merge):**
1. Human labelling: rater accounts, pools, agreement statistics, the three-rater, roughly 60-chat first round. This is the blocking item.
2. The data-rights quarantine and the model approval gate (`phase0`), with the Mac agent.
3. Gold dev and held-out sets, frozen before tuning; the gate thresholds.
4. The Hermit-only reader fine-tune on gold labels.
5. High Risk test chats (careful handling), and E-focused chats.

**Depends on the Hermit–Phantom integration:**
1. A single taxonomy file that includes the 13 tones next to marks and patterns (today `felixa_taxonomy.json` has none).
2. The one-output schema (so a label means the same thing in both products, and Phantom's `trains:["hermit","phantom"]` rows have a common target).
3. Merging the two Training Lab lines (`main` and `phase0`), which means merging the two Masters first.
4. Registry slots for `phantom` and a shared reader task; measuring Phantom's ratings against human labels (none exist for the 13 tones).
5. Deciding whether Phantom's ratings come from the shared reader or stay a separate prompt (this decides whether one model can serve both).

## 6. Functional inventory

Format: *component (intended)* · **status** · implementation (repo @ branch: file:function) · deployed? · evidence · missing · depends on · next action.
Repos: **H** = Felixa-Hermit, **P** = Felixa-Phantom. Branches: `hm` = `hermit-master` (deployed), `main`, `pma` = `claude/phantom-master-approval`.

### 6.1 Felixa Master

| # | Component | Status | Implementation | Deployed | Evidence | Missing | Depends on | Next |
|---|---|---|---|---|---|---|---|---|
| M1 | Owner and member sign-in (password, authenticator, passkey, reset, invite) | VERIFIED FUNCTIONAL | H@hm `server.py _login/_login_code`, `auth.py`, `passkey.py` | Yes, `master.felixahealth.com` | Test suite; journey sign-in; `/healthz` live | `cryptography` missing in my env (1 test) | none | none |
| M2 | Organisations, workplaces, members, roles | VERIFIED FUNCTIONAL | H@hm `store.add_org:245`, `memberships` | Yes | Tests + journey | individual (no-org) users | none | decide if individuals exist |
| M3 | Access request → approval → code | VERIFIED FUNCTIONAL (local) | H@hm `licensing.request_access:507`, `_admin_decide:800`; H@main adds setup gate | `hm` yes, `main` no | Journey 3/3 | live volume unknown | owner approves by hand | decide flow (hold vs release) |
| M4 | Self-signup (trial without approval) | VERIFIED FUNCTIONAL, conflicts with M3 | H@hm `licensing.signup:428` | Yes, `self_signup` is ON | Live `/api/license/config` | policy decision | none | decide: off or approval-gated |
| M5 | Trial, extension, expiry | VERIFIED FUNCTIONAL (local) | H@hm `licensing.compute:162`, `_admin_set:709` | Yes | Journey 10a/10b | two trial clocks (14 vs 28) | pma unifies | unify |
| M6 | Payments, ledger, paid period | SIMULATED | H@hm `_admin_ledger:771` | Yes (manual) | Journey step 7 | processor, auto charge, invoice, refunds | `docs/BILLING_DESIGN.md` | build design step 1 after decisions |
| M7 | Product-specific licence (Hermit / Phantom) | MISSING on `hm`; VERIFIED on `main` | H@main `licensing.py` (`product_of`, `activate`, `PRODUCTS`) | **No** | Journey on `main` 67/68 | deploy; merge | merge of `main` + `hm` | reconcile branches first |
| M8 | "Both products" licence | MISSING | none | — | no `both` in any `licenses` code | whole concept | M7; pricing | design (see section 7) |
| M9 | Engine family entitlement (`product_on`, `family_refused`) | IMPLEMENTED BUT UNTESTED end to end | H@pma `store.py product_on`, `gateway.py` | No | `test_hermit_gateway.py` additions (not run end to end) | link to licence table; Phantom image | M7, M10 | fold into M7 |
| M10 | Gateway for the Hermit app (access code per organisation, caps, pause) | PARTIALLY FUNCTIONAL | H@hm `gateway.py handle:259, _analyse:339`, `store.access:702` | Yes, `app.felixahealth.com` (302 to login) | Tests; live reachability | not tied to `licenses`; "a pilot lock, not accounts" | M5 | decide fate vs licence tokens |
| M11 | Usage metering and caps | PARTIALLY FUNCTIONAL | H@hm `licensing.use:482`, `store.record_usage:284` | Yes | Journey 6/6c | three unconnected counters | none | unify reporting |
| M12 | Device tokens, revoke | VERIFIED FUNCTIONAL | H@hm `licensing._install:296`, `revoke-install` | Yes | Journey 10e | none | none | none |
| M13 | Access boundary (file served only to a licensed product) | PARTIALLY FUNCTIONAL | H@hm `licensing.serve_app:545` | Yes | Journey X2: cross-product allowed | product check | M7 | add product check |
| M14 | Cancellation / suspend | PARTIALLY FUNCTIONAL | H@hm `_admin_set` (`suspended`) | Yes | Journey 10c/10d | customer-initiated cancel; subscription object | M6 | design |
| M15 | E-mails (request, approval, locked, reminders), Resend | IMPLEMENTED BUT UNTESTED live | H@hm `mailout.py`, `mail_html.py`, `resend_api.py` | Yes (SMTP vars set) | Outbox files in journey (16 written, none sent) | live delivery not checked | Resend | send one test from Master |
| M16 | Keys vault, organisation keys, owner approval | IMPLEMENTED BUT UNTESTED live | H@hm `keys.py`, `vault.py` | Yes | tests (`test_zkeys`) | none seen | none | none |
| M17 | Customer pages, owner licences page | IMPLEMENTED BUT UNTESTED (UI) | H@hm `web/licences.*`, `web/app.js` | Yes | Not clicked | screens vs product | M7 | UI test after merge |
| M18 | Mac link to Ollama (Tailscale) | **PARTIALLY FUNCTIONAL / DOWN** | H@hm `railway/ts_forward.py`, `start.sh` | Yes | Live logs: 182 failures, 0 successes | link works | owner's Mac, Tailscale | repair or move reader |
| M19 | Master reachable at `www…/master` | VERIFIED FUNCTIONAL | H@hm `site/web/serve.py` | Yes | `/master/healthz` 200 | none | none | none |

### 6.2 Hermit

| # | Component | Status | Implementation | Deployed | Evidence | Missing | Depends on | Next |
|---|---|---|---|---|---|---|---|---|
| H1 | FEM stage tracking | VERIFIED FUNCTIONAL | H@hm `engine/server/ptb_app/felixa_fem/analyze2.py:analyze` | In image | CI subset 1,142 pass | human-label accuracy | gold labels | label first |
| H2 | DEM (de-escalation ladder) | VERIFIED FUNCTIONAL | `felixa_fem/dem.py:read`, `dem_ai.py` | In image | tests | untested vs people | gold labels | same |
| H3 | TEM and High Risk | VERIFIED FUNCTIONAL (rules); accuracy UNVERIFIED | `felixa_safety/tem*.py`, `hermit_tem.py` | In image | tests | grooming, secrecy-plus-image gaps; no High Risk test chats | test chats | write them |
| H4 | Hermit AI reader (cues, escalation, toxic) | PARTIALLY FUNCTIONAL | `hermit_reader.py` | In image | tests; live reader link is down | live reader status UNVERIFIED | M18 or Claude login | check which reader is live |
| H5 | Tension layer (six tense signals) | IMPLEMENTED BUT UNTESTED (not in CI subset) | `tension_ai.py` | In image | tests exist, not run by me | accuracy | gold labels | run, then label |
| H6 | Pattern library and detectors | VERIFIED FUNCTIONAL (rules) | `patterns.py`, `pattern_detect.py`, `accuracy/pattern_registry.csv` | In image | tests | 93 patterns definition only | owner decisions | none |
| H7 | Final checks (`verify.py`) | VERIFIED FUNCTIONAL | `verify.py` | In image | tests | none | none | none |
| H8 | Conflict/Empathy/Passive-aggressive | VERIFIED FUNCTIONAL | `tracks.py`, `tracks_ai.py` | In image | tests | single source with Phantom | none | one package |
| H9 | Hermit app (single HTML) + licence script | PARTIALLY FUNCTIONAL | `hermit-app/index.html` (licence block ~10696) | Yes, `www…/hermit/` loader answers 200 | static analysis | client check can be bypassed | M13 | enforce server-side |
| H10 | Website `www.felixahealth.com` | VERIFIED FUNCTIONAL | `site/`, `site/web/serve.py` | Yes | HTTP 200 | none | none | none |

### 6.3 Phantom

| # | Component | Status | Implementation | Deployed | Evidence | Missing | Depends on | Next |
|---|---|---|---|---|---|---|---|---|
| P1 | 13-tone rating engine | VERIFIED FUNCTIONAL (plumbing, fake model) | P@main `analysis.py`, `rules.py` | Service yes, not reachable | Phantom tests; real-model accuracy UNVERIFIED | human labels | none | none |
| P2 | Measures, health score, alerts, badges | VERIFIED FUNCTIONAL (rules) | `measures.py` | Same | tests | thresholds are "our own starting choice" | none | none |
| P3 | Vibe Check, High Risk page, incidents | VERIFIED FUNCTIONAL | `vibe_check/`, `high_risk.py`, `incidents.py` | Same | tests (1 flaky) | none | none | fix the failing test (PR #20) |
| P4 | Phantom licence client | IMPLEMENTED BUT UNTESTED against a real Master | `licence.py`; gate in `app.py:356-365, 1972` | Yes | Tests use `FakeMaster` | real Master returns no `product`/`engine` | M7 | test against merged Master |
| P5 | Phantom app availability | DISCONNECTED | Railway `Felixa-Phantom`, `FELIXA_ALLOWED_HOSTS` | Service SUCCESS | `phantom.felixahealth.com` has no DNS | DNS record, Railway custom domain | owner | add domain |
| P6 | Phantom website pages | VERIFIED FUNCTIONAL | `site/phantom_pages`, `site/build_phantom.py` | Yes (`/phantom/` 200) | HTTP | none | none | none |
| P7 | Mac Ollama over Tailscale | IMPLEMENTED BUT UNTESTED | P@main `tailnet.py`, `ts_forward.py` | Yes | Log shows only Railway health checks and Ollama model pulls | link result | Mac | check |

### 6.4 Integration and Training Lab

| # | Component | Status | Implementation | Deployed | Evidence | Missing | Depends on | Next |
|---|---|---|---|---|---|---|---|---|
| I1 | Sealed Phantom copy (byte-for-byte, hash-checked) | IMPLEMENTED BUT UNTESTED in production | H@`claude/phantom-sealed-copy` `engine/phantom/`, `PHANTOM_SOURCE.md` | No | 1 test passes | not shipped by `Dockerfile` | none | decide whether to ship as a copy or as a package |
| I2 | Bridge (Phantom in a worker, Hermit's reader answers) | IMPLEMENTED BUT UNTESTED | `engine/phantom_bridge/host.py run_phantom`, `worker.py` | No | 19 tests (fake model) | never run with a real reader | I1 | one real run |
| I3 | `engine.family` hermit / phantom / both | IMPLEMENTED BUT UNTESTED | `ptb_app/phantom_family.py run`, `pipeline.run`, `main.py` | No, `HERMIT_PHANTOM` off | tests | not wired to licences | I2, M9 | after M7 |
| I4 | Training Lab: Teach / Play / Rate | PARTIALLY FUNCTIONAL | `teach_*.py`, `web/teach*.js` | Yes | tests; live counts UNVERIFIED | no gold labels | raters | recruit raters |
| I5 | Mac pipeline (curriculum, QLoRA, gate, publish) | PARTIALLY FUNCTIONAL | `accuracy/train_on_mac/` | Mac only | silver results, tuned 14B no gain | gold data | I4 | wait for I4 |
| I6 | Model registry, owner approval, rights quarantine, Mac agent | IMPLEMENTED BUT UNTESTED live | H@`training-lab/phase0` `models_registry.py`, `rights.py`, `mac_agent.py` | No (draft PR #129) | tests | merge, deploy | merge order | merge after Master reconcile |
| I7 | Training Lab Phantom engine chooser, shared judgements | IMPLEMENTED BUT UNTESTED | H@main `teach_routes.py`, `teach_store.py` (`phu-`/`phn-` ids) | No | tests | not on `hm` | merge | same |
| I8 | One taxonomy source | PARTIALLY FUNCTIONAL | H@`phase0` `taxonomy/felixa_taxonomy.json` | No | Hermit only | the 13 tones | decision on 13 | extend |

## 7. Diagrams

### 7.1 Actual current system (2026-12-08)

```
 CUSTOMERS                                 FELIXA RAILWAY (project "Hermit Master", deployed hermit-master@cd9f0ec)
                                           +-------------------------------------------------------------+
  Hermit user ──► www.felixahealth.com ──► | "Felixa-Hermit" (HERMIT_ROLE=website): marketing site,      |
  (browser)        /hermit  /phantom       |   Hermit page, loader, /master pass-through ────┐            |
                   /phantom/ marketing     +--------------------------------------------------|----------+
       │                                   +--------------------------------------------------▼----------+
       │  access code ──► app.felixahealth.com ──► | "Felixa Master" (one container)                      |
       │                                           |  owner-dashboard: licences (per org),  gateway,      |
       │  licence token ──► master.felixahealth.com|  ledger (manual), Teach/Play, keys, models, mail     |
       │                                           |  engine (FastAPI :8795): FEM, DEM, TEM, High Risk,    |
       │                                           |  Hermit reader, tension, patterns, tracks             |
       │                                           |  SQLite on /data volume                               |
       │                                           +-----------+--------------------+---------------------+
       │                                                       │ Tailscale forward  │ Resend (mail)
       │                                                       ▼  (FAILING)         ▼
       │                                          owner's Mac: Ollama + training    e-mails to owner / customers
       │
  Phantom user ─X─► phantom.felixahealth.com  (no DNS)
                                           +-------------------------------------------------------------+
                                           | RAILWAY project "Phantom", service Felixa-Phantom @ main 58d69cd |
                                           |  own app: 13-tone rater, measures, Vibe Check, High Risk,   |
                                           |  incidents; own licence.py ──► asks Master (/api/license/*) |
                                           |  own SQLite vault; own Ollama setting                       |
                                           +-------------------------------------------------------------+

  NOT DEPLOYED (draft branches):  sealed Phantom copy → bridge → engine.family → Master approves family
                                  product-aware licence (main)     Training Lab phase 0 / engine chooser
  Shared code today: felixa_safety (25 files) and tracks (2 files) COPIED between the two repos.
  Shared AI reader: none live.   Shared accounts: none (Phantom shares Master's per-organisation licence, product-blind).
```

### 7.2 Intended final architecture (to be confirmed by you)

This is derived from your instruction ("Master centrally manages all commercial and administrative operations") and from the draft branches. It is a proposal for you to correct, not something I built.

```
                            FELIXA MASTER  (single source of truth)
   +----------------------------------------------------------------------------------+
   | Identity:  organisations, members, individuals, roles, sign-in, devices          |
   | Commerce:  requests, approvals, trials, plans, payments (processor), invoices,    |
   |            subscriptions, cancellation                                            |
   | Entitlements: product = hermit | phantom | both  ·  functions  ·  limits  ·  engine |
   | Metering:  one usage ledger per org and product                                   |
   | Audit, e-mail, keys, admin UI                                                     |
   +-----------+----------------------------------+-------------------+---------------+
               │ one licence API (product-aware)  │                   │ models, taxonomy
               ▼                                  ▼                   ▼
        HERMIT app / site                  PHANTOM app / site     TRAINING LAB
               │                                  │               Teach · Play · Rate (human gold)
               └──────────────┬───────────────────┘               Mac pipeline → gate → registry
                              ▼                                   owner approves per product & task
                 FELIXA BEHAVIOURAL ENGINE (one package, one release)
   +----------------------------------------------------------------------------------+
   | Shared taxonomy: marks T/I/E/B/D · stages · 13 tones · reactions · patterns       |
   | DETERMINISTIC: masking, High Risk/TEM floor, FEM/DEM arithmetic, pattern detectors,|
   |                verify checks, measures, badges, alerts, health score               |
   | TRAINED: per-message reader (T, I, E, tones, banter, sarcasm), marks model,        |
   |          ranking and abstention  — one output schema, per-product approved model   |
   | Product views:  Hermit = escalation focus   ·   Phantom = community-health focus   |
   +----------------------------------------------------------------------------------+
                              ▼ reader backends: Ollama (Mac) · Claude · OpenAI · fine-tuned model
```

## 8. Recommended order (no work started; for your decision)

1. **Reconcile `main` and `hermit-master`** (22 conflicting files). Everything else depends on one Master line. This is the largest piece of avoidable duplication.
2. **Make the licence product-aware on that line** (take `main`'s `licenses.product`), add the product check to `serve_app`, add a "both" decision (two linked organisations, or a product set per organisation), and return `product` and `engine` to Phantom as its client expects.
3. **Close the approval bypass** (live self-signup) or decide it is intended.
4. **Phantom live**: add the `phantom.felixahealth.com` DNS and Railway domain, then test against the reconciled Master.
5. **Billing step 1** (auto-raised charges, hand-recorded payments) from `BILLING_DESIGN.md`, or choose a processor first.
6. **Repair the Mac link** or move the reader (all live AI reading depends on it or on the Claude login).
7. Then the behavioural merge: one taxonomy (add the 13 tones), one output schema, `tracks` and `felixa_safety` as one package; decide if Phantom's ratings come from the shared reader.
8. Training Lab: human labelling now (not blocked by 1 to 7), merge `phase0` and the engine chooser after step 1.

## 9. Housekeeping and risks seen

- A fixed test access code (`HERMIT_APP_CODE`) is set on live Master. It is a standing credential.
- GitHub Actions is blocked by billing, so no CI has run on `hermit-master` since Dec 7.
- Master logs show routine internet scanning (probes for `/openai`, `/cloudformation`, `/secrets`); in the sample I read, each got a 308 redirect to the canonical address or a 404.
- I linked three scratch folders to your Railway projects with `railway link` (CLI only; no change to Railway). The Phantom clone, an export of `main`, an export of the integration branch and the journey scripts are in the session scratchpad, outside the repository.
