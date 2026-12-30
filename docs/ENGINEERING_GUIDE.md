# Felixa Hermit: Engineering Guide

Status: 2026-11-25. Branch `accuracy-harness`. Written for engineers who join the project and want to understand it in one sitting.

## 1. The idea in one minute

Chats turn toxic in steps. A flat reply comes first, then a jab, then two people hit back at each other, and only later does anyone write something a word filter would catch. Most tools react at the last step. Felixa Hermit reads the steps before it.

Hermit reads a group chat message by message and marks five things:

| Mark | Plain meaning |
|---|---|
| T Tension | The first sign the mood is cooling: a short, flat or sarcastic reply. Nobody is attacked yet. |
| I Hostile incident | The first message that attacks or belittles a person. The tone clearly turns. It can repeat when another person joins the conflict. |
| E Conflict | Two people hit back and forth. The chat is now a fight, not a joke. |
| B Breakdown (S4) | The exchange has broken down: open abuse or hate, one side leaves or goes silent, and the chat can no longer work. |
| Toxic | Trash talk and verbal abuse: insults, name-calling, slurs, mocking, shaming. It hurts feelings and puts no body in danger. |
| D (de-escalation) | A message where someone tries to calm the situation: an apology, backing down, asking to stop, suggesting a break. Only teachers mark it for now. |
| HR High Risk | Since 2026-11-25 the engine uses this definition too (menacing watching, doxing and "I know who you are" stay High Risk by the owner's decision). Danger to a person: a threat or plan to hurt someone, a weapon, urging others to harm, intent to self-harm, or grooming and sexual exploitation of a child. A human must look now. Insults and trash talk are Toxic, not High Risk. |

The first T, I, E and B come in that order. Each can repeat while the chat goes back and forth, and one message carries one of them. Toxic and HR can sit on any message, as many as the chat has.

The owner of a community sees counts and trends (for example "3 conflicts this week"). A moderator sees the exact messages. A person who teaches the system sees a chat, the marks two readers gave it, and answers yes or no.

The second half of the project is learning. Two readers mark every chat. Where they disagree, a person decides who is right. Those decisions train a small local model (Ollama) so it gets better at the same task.

## 2. The system map

```
                    chat export (any file)
                           |
                           v
   +------------------------------------------------+
   |  ENGINE   (FastAPI, port 8795)                 |
   |   file reader  ->  messages                    |
   |   reader  ->  per-message candidates           |
   |       Ollama (local)  |  Claude login (opt-in) |  word rules (fallback)
   |   rules on top of the reading:                 |
   |       FEM (stages S0-S4)  TEM (toxic, High Risk)  DEM (resolution)
   +------------------------------------------------+
            |  numbers only                |  full reading (T, I, E, Toxic, HR)
            v                              v
   +------------------+          +-----------------------------+
   | OWNER DASHBOARD  |          | TEACH (same server)         |
   | hermit.db        |          | teach.db: masked chats +    |
   | counts, no text  |          | the people's answers        |
   +------------------+          +-----------------------------+
                                           |  export: training file + held-out file
                                           v
                              +-----------------------------+
                              | MAC: LoRA fine-tune         |
                              | tuned model -> Ollama       |
                              | score on held-out chats     |
                              +-----------------------------+
```

Four ideas hold the design together:

1. **The model reads, the rules decide.** The AI reader turns each message into a small structured reading. Deterministic, tested rules (FEM, TEM, DEM) turn those readings into stages and marks. You can test the rules without a model.
2. **Numbers and text live in different files.** `hermit.db` holds counts only. `teach.db` holds masked chat text. The first database keeps its promise because the second exists.
3. **Local first.** Ollama runs on the owner's machine. Claude is a second opinion that is off unless someone turns it on, because it sends text to Anthropic.
4. **A held-out set never trains.** About one chat in five is fixed (by hash of its id) as the exam. Nothing from it enters training.

## 3. Where each piece sits

| Folder | What is in it |
|---|---|
| `engine/` | The engine. Python, FastAPI. FEM, TEM, DEM, safety and High Risk detectors, the file reader, the Hermit AI reader. Start at `engine/HERMIT.md`. |
| `engine/server/ptb_app/` | The engine code. `main.py` is the API. `hermit_reader.py` is the AI reader. `felixa_fem/`, `felixa_safety/` hold FEM and TEM. `filetypes.py`, `parsing.py` read files. |
| `owner-dashboard/` | The dashboard. Python standard library only, SQLite. `server.py` is the web server, `store.py` the main database, `engine_connector.py` talks to the engine. |
| `owner-dashboard/teach_*.py` | The Teach feature: `teach_reading.py` (marks and comparing), `teach_store.py` (teach.db), `teach_routes.py` (API), `teach_ingest.py` (upload and reading of chat files). |
| `owner-dashboard/web/` | The pages. `teach.html`, `teach.js`, `teach.css` are the Teach page. |
| `accuracy/` | The accuracy lab: sample chats, scoring tools, the queue builder `teach_queue.py`, results notes. |
| `accuracy/train_on_mac/` | Training tools for the owner's Mac: dataset builder, scorer, guide. |
| `deploy/` | Docker Compose for the engine, dashboard and Caddy; backup script. Written, not yet built into images. |
| `.github/workflows/ci.yml` | Continuous integration. |
| `docs/` | This guide and its screenshots (`docs/images/`). |

Two services, two ports by default: engine `8795`, dashboard `8810`. Ollama listens on `11434`.

## 4. How one chat becomes marks

1. **A file arrives.** The engine's file reader looks at the content, not the file name. It reads WhatsApp, Slack, Teams, Discord and Telegram exports, Instagram and Messenger JSON, CSV, plain text, PDF, Word, Excel, web pages, mail, message databases and archives. It returns a list of messages: who, text, time.
2. **A reader looks at each message.** The reader writes a short structured note per message: which behaviours show up, how strong, aimed at whom, and whether the writer agrees or disagrees. The note is a small JSON object (`n`, `codes`, `intensity`, `target`, `stance`). The Hermit AI reader (`hermit_reader.py`) reads every message with a prompt in five layers: cues and pre-toxic behaviours, escalation, toxic wording, resolution steps for DEM, and High Risk acts. Ollama reads first. The Claude login reads only when it is switched on. The word rules read when neither is available. `HERMIT_READER` forces one. After the five layers a short second look (`hermit_look.py`) runs the hints and the AI pattern pass over the windows the reader marked, at most six windows, and checks the patterns the AI named. A monitoring demand (`coercion.py`, act `monitoring_demand`) needs demand or control wording or a refusal just before it: a plain question while people arrange to meet makes no match.
3. **Rules turn readings into stages.** FEM (`felixa_fem/`) gives every message a stage S0 to S4 and finds T, I, E and B: the first message at stage 1, 2, 3 and 4. A teacher can mark each again while the chat goes back and forth. A stage 3 needs clear attacks from two different writers. TEM (`felixa_safety/tem*.py`) scores toxic wording and High Risk acts per message, with a word lexicon and detectors. DEM (`felixa_fem/dem.py`, and `dem_ai.py` next to `main.py`) judges whether a conflict was resolved, from levels D0 to D4.
4. **Results leave in two shapes.** The dashboard keeps counts per workplace (messages in scope, low, medium, high, conflicts, disagreements, highest stage, resolved episodes). The Teach feature keeps the full reading, message by message, so a person can check it.

**Community policies (since 2026-11-26).** A policy says which kinds of behaviour a community treats as a breach. A policy list is a version and policies; each policy is a short code, one or more categories and on or off. The categories are threats, harassment, pressure, provocation, retaliation, spam and toxic wording. One more category, High Risk (`hr_safety`), belongs to the built-in policy `HR-SAFETY`, which is always on and cannot be edited, switched off, removed or sent in a request.

- Where it lives: `offence_policy.py` holds the design (`PolicyList.make`, `MARK_CATEGORY`, `NO_CATEGORY`, the confirmation step `to_records`). `policy_match.py` reads a finished result and returns the `policy` block. `main.py` accepts an optional `policies` object (`{version, items: [{id, categories, enabled}]}`) in `POST /api/analyse` and an optional JSON body with the same `policies` in `POST /api/sources/{id}/analyse`. No list means only `HR-SAFETY`. A bad list gets a 422 with the code `invalid_policies` and a plain message.
- What counts as a finding: High Risk and counted toxic matches (`safety.tem.matches`), FEM events with an ESC code in `MARK_CATEGORY` that are counted and meant, FEM timing marks, flags and patterns whose behaviour or key is in `FLAG_CATEGORY_EXTRA`, `escalation_adapter.FLAG_TO_ESC` or `PATTERN_CATEGORY`. One message that shows one kind of breach is one finding, whatever number of sources saw it. Marks that only describe how people talk (`NO_CATEGORY`, and every flag or pattern in no table) are counted as `describing` and never matched.
- The block: `{version, policies: [{id, categories, enabled, builtin, count, findings}], findings, matched, unmatched, describing, confirmed: 0, note}`. A finding is `{id, n, person, mark, marks, category, strength, source, hr, confirmed: false}`: codes and numbers only, no text. Pure and deterministic: no model, no network, nothing stored. The first look of a running job has no `policy` block; the final result has it. Every finding stays an unconfirmed candidate; confirmation by a person (`offence_policy.to_records`, `offence_store.py`) is a later step and nothing calls it yet.
- The mapping tables are the owner's to confirm. A test (`tests/test_policy_match.py`) fails when a pattern key is in neither the mapped table nor the describing-only set.
- Tests: `tests/test_policy_api.py` (bad list, default list, categories on and off, HR-SAFETY locked, determinism, source analysis) and `tests/test_policy_match.py` (tables, each source, one finding per message).
- The app (`hermit-app/index.html`) keeps the list in the browser (`localStorage`), sends it with each analysis and shows `result.policy` on the Policies page and as a small line or badge on Flags and Insights. It matches nothing itself.

The reader is the part that changes most from model to model. That is why the project measures accuracy against human labels and trains the reader on human answers.

## 5. Privacy rules (these are hard rules)

- `hermit.db` stores numbers only: no chat text, no names of people. It holds accounts, organizations, workplaces and counts.
- `teach.db` stores chat text, because teaching needs it. It is a separate file with its own backup.
- Real chats enter the queue only with the consent box ticked. The server masks the people as P1, P2, whatever the sender did. The names inside the message text are replaced too (the sender names and the owner's roster; see `docs/NAME_REPLACEMENT.md`). The rules can miss a name, and the consent text says so.
- Claude reads text through the owner's Claude login. That sends the masked text to Anthropic. It is a separate box on the upload and it is the owner's choice. Ollama never leaves the owner's computer.
- An uploaded file is read, then forgotten. The engine deletes each upload as soon as its messages are read. Only masked windows that enter the queue are stored.
- Only the owner uploads chats and exports data. A teacher sees the Teach page and nothing else.
- Exports contain real chats only when they carry the consent flag.
- Browser pages run under a strict content security policy: no inline scripts, no inline styles. All chat text is escaped before it reaches the page, and a test checks it.

## 6. The teaching loop

A step-by-step guide with diagrams for annotators lives in [`OLLAMA_TRAINING_GUIDE.md`](OLLAMA_TRAINING_GUIDE.md).

```
 chats (made-up samples or real, any file)
        |
        v
 two readers mark each chat           reader A: Ollama (else word rules)
        |                             reader B: Claude (if allowed, else word rules)
        v
 QUEUE = every chat where they differ  +  a fixed 10% of the agreed ones
        |
        v
 a person answers two blocks per chat:
   block 1: T, I, E          block 2: Toxic, High Risk
   choice:  A is right | B is right | my own marks | none
        |
        v
 export:  training file (about 4 in 5)   held-out file (about 1 in 5)
        |
        v
 Mac: build dataset -> LoRA fine-tune -> load in Ollama -> score on held-out
        |
        v
 keep the tuned model only if the held-out numbers improve
```

Why this order:

- **Disagreements first.** When both readers agree, the chat teaches little. When they differ, one is wrong and the person says which.
- **A 10% sample of agreements.** Two readers can be wrong in the same way. The sample is how that shows up.
- **Own marks.** Choosing "my own marks" opens a row with one cell per message. The T, I, E order is enforced: a cell that would break it is greyed out. Toxic and HR can go on any message.
- **Speed.** Arrow keys answer (right = reader A, down = reader B, left = my own marks, N = none, B = back). Agreed blocks fold into one line.

### What the Teach page looks like

Three screenshots sit in `docs/images/` (and next to this guide in the shared folder):

- `teach_choices.png`: one chat with its messages numbered. The two readers' marks sit side by side as large buttons. A red bar says where they differ. The reader logos show who marked what. Toxic and High Risk sit below as a second decision.
- `teach_pick_marks.png`: the row that opens when neither reader is right. One cell per message, coloured by stage. A cell that would break the T, I, E order is greyed out. Small logos on a cell show which reader marked that message.
- `teach_add_chats.png`: the panel for adding chats. The owner chooses any chat file, ticks the rights box, and decides whether Claude may read it as the second reader.

The training target is the "marks task": the model reads a chat and answers with a JSON object of the five marks (`accuracy/train_on_mac/marks_task.py` has the exact prompt and the parser). The same file is used to train and to score, so the numbers are comparable.

Open decision: the tuned model answers the marks question directly, while the engine's FEM and TEM use per-message readings. Two ways to connect them: use the tuned model as a third reader in the queue (a better first guess for the next round), or add an adapter so the engine uses its marks directly once it beats the current engine on held-out chats. Nobody has built either.

## 7. Accounts and access

- **Owner:** full access. Creates teachers, loads chats, exports data.
- **Teacher:** may use the Teach page. A teacher signs in like everyone else and lands on the Teach page. The owner invites a teacher on that page; the teacher opens a one-time link, sets a password and adds an authenticator key.
- **Customer** (organization admin or viewer): sees only their organization's numbers. A customer who is not a teacher gets "not found" on every Teach route.
- **Sign-in:** password (12+ characters, scrypt) plus a one-time code from an authenticator app. Sessions are cookies, `HttpOnly` and `SameSite=Strict`. Failed attempts are rate-limited.

## 8. Run it yourself

You need Python 3.10 or newer. For the AI reader you also need Ollama (`ollama pull qwen2.5:14b`). The Claude login is optional.

**Engine**
```
cd engine
python3 -m venv .venv
.venv/bin/pip install "fastapi>=0.110" "uvicorn>=0.27" "httpx>=0.27" "python-multipart>=0.0.9" "pydantic>=2" "pypdf>=7.4.2" "cryptography>=42"
PTB_HOME=/tmp/hermit-engine PTB_PORT=8795 ./run.sh
curl http://127.0.0.1:8795/api/options          # lists which readers are available
```

**Dashboard**
```
cd owner-dashboard
export HERMIT_DATA=/tmp/hermit-data HERMIT_PORT=8810 HERMIT_ENGINE_URL=http://127.0.0.1:8795
export HERMIT_OLLAMA_MODEL=qwen2.5:14b
python3 manage.py create-owner you@example.com       # asks for a password, prints the authenticator key
python3 server.py
```
Open `http://127.0.0.1:8810/`, sign in, then open **Teach**. Under **Owner tools** you can invite teachers, add chats (any supported file), and download the training and held-out files.

**Load sample chats from the command line**
```
cd accuracy
python3 run_engine.py data/sample_unlabelled.json readings_a.json --engine ollama --model qwen2.5:14b
python3 run_engine.py data/sample_unlabelled.json readings_b.json --engine claude_cli    # made-up chats only
python3 teach_queue.py --chats data/sample_unlabelled.json --a readings_a.json --reader-a ollama --b readings_b.json --reader-b claude --source sample --url http://127.0.0.1:8810 --key "$(cd ../owner-dashboard && python3 manage.py show-ingest-key)"
```

**The settings that matter**

| Setting | Meaning |
|---|---|
| `HERMIT_DATA` | Folder for `hermit.db`, `teach.db` and the secrets. |
| `HERMIT_PORT`, `HERMIT_HOST` | Where the dashboard listens (default 127.0.0.1:8810). |
| `HERMIT_SECURE=1` | Set when serving over HTTPS (sets the Secure cookie flag). |
| `HERMIT_ENGINE_URL` | Where the engine is (default `http://127.0.0.1:8795`). |
| `HERMIT_READER` | `auto`, `ollama`, `claude_login` or `rules`. |
| `HERMIT_CLAUDE_LOGIN=1` | Lets the numbers pipeline use Claude as a fallback (testing only). |
| `HERMIT_CODEX_LOGIN=1` | The same for the OpenAI login: the Codex command on this computer, signed in with ChatGPT (`codex login`). Testing only, made-up chats only. Order: Ollama, Claude login, OpenAI login, word rules; `HERMIT_READER=codex_login` forces it. `PTB_CODEX_BIN` and `PTB_CODEX_MODEL` (engine) name the command and a model. Written from the command's documented options; not yet run against the real command. |
| `HERMIT_OLLAMA_MODEL` | Which Ollama model the readers use. |
| `HERMIT_INGEST_KEY` | The key scripts send to load items or numbers. |
| `PTB_HOME`, `PTB_PORT`, `OLLAMA_URL` | The engine's data folder, port and Ollama address. |

`python3 owner-dashboard/check_setup.py --dashboard URL --engine URL --ingest-key=KEY` checks every link.

## 9. Test it

| What | Command | Count today |
|---|---|---|
| Dashboard and Teach | `cd owner-dashboard && python -m pytest -q tests` | 79 |
| Training tools (no Ollama needed) | `python accuracy/train_on_mac/test_marks.py` | 10 |
| Queue builder | `python accuracy/tests/test_teach_queue.py` | 2 |
| Accuracy metrics self-test | `cd accuracy && python tests/test_metrics.py` | 1 file |
| Engine subset (DEM, Hermit reader, TEM, safety, FEM, upload read-back) | see `.github/workflows/ci.yml` | about 1,100 |
| Community policies | `cd engine && python3 -m pytest -q tests/test_policy_api.py tests/test_policy_match.py tests/test_offence_policy.py` | 40 |

CI runs all of these on every push. The engine has about 22,000 tests in total; the full suite has not been run to completion.

How the Teach page was checked in a real browser (not part of CI): a script signs in as a teacher, answers with the keyboard, undoes with B, reloads and checks that answers persist, injects `<img onerror>` text into a chat to prove it is escaped, and uploads a real WhatsApp export to the real engine with the Claude login reading it.

## 10. How accurate is it? (an honest answer)

No human labels exist yet. All numbers below come from "silver" labels made by Claude on made-up chats, and the AI reader in those runs was also Claude, so both can share blind spots. Read the numbers as direction, not as accuracy.

- 32 pilot chats, AI reader (Claude login): FEM stage exact 78%, within one stage 96%, weighted kappa 0.85. The word rules scored 53%, 80% and 0.31.
- I lands on the right message in 12 of 12 cases found. T is exact in 15 of 20. E is the weakest mark and is placed one or two messages late in about half the cases.
- TEM lexicon check on the public Davidson tweets: stage 3 and above now catches about 77% of hate and 75% of offensive tweets (it caught about 3% before one fix) and flags 8.8% of tweets labelled "neither".
- Ollama (qwen2.5:14b) has not been measured on the sample sets.
- Hermit route, final checks (2026-11-30): the engine's flags (up to Level 3, at most 80) and its patterns (at most 16) now get the same one-call-each check as the old AI route (`pipeline.hermit_checks`); a check that is not confirmed only hides the item at the default levels, it never touches High Risk, Toxic or TEM. On 41 made-up chats with Haiku, flag precision at Level 2 went 82% to 98% with flag recall unchanged (47%), look-alike chats with something at Level 2 3 to 0 of 22. Not measured with the local model. See `engine/README.md`.

Known gaps, most serious first:

1. **Grooming** is read by the AI reader only (age probe, private channel, secrecy from parents, picture request, meeting, gifts; a young person must show in the chat). Since 2026-11-25. It is untested on real chats: no accuracy number exists, and the word rules do not read it.
2. **Threats** do not raise the FEM stage. High Risk handles them. An owner decision is open.
3. **High Risk over-fires** compared with the silver labels (some of those are label errors).
4. **E is placed late.** A reader instruction aimed at the answer-in-kind message is the proposed fix.
5. **93 of 304 patterns are definition only** (including all 49 gaming patterns). They have text but no detector.
6. **The 12 new Pattern Library entries are not validated on real chats.** The Hermit engine's Pattern Library now has 39 patterns (22 older ones, 12 added on 2026-11-26 and 5 Toxic-level ones added later the same day, so 17 new patterns are not validated; the 5 are `insult_after_missed_promise`, `contempt_after_question`, `conditional_threat`, `pressure_to_hostility`, `debt_then_attack`; the 12 are: `tit_for_tat`, `criticism_cascade`, `failed_repair`, `pile_on`, `scapegoating`, `ignored_in_group`, `help_unanswered`, `dissent_shut_down`, `mood_spread`, `us_vs_them`, `ultimatum_ladder`, `tilt_spiral`). The wording, steps and word-rule detectors are written and tested on made-up chats only. No accuracy number exists. The research ratings in the spec come from memory and must be checked before they go in any document. Seven of the 12 are group patterns (three or more speakers; a role such as `joining` can be played by several people); the 5 are pair patterns. The research base of the 5 has not been checked. Every pattern in a result also carries a `tier` (`toxic` or `pre_toxic`, from the safety layer's Toxic, High Risk and TEM S3 results inside the pattern's span; see `engine/README.md`).

## 11. Rules the project keeps

- **Hermit only.** Other apps are not merged in.
- **The Pattern Library is frozen.** Nothing changes it, and no published result changes, without the owner's approval. A change ships as a patch plus its measured effect. Exceptions so far: on 2026-11-26 the owner approved unfreezing it to add 12 patterns and then 5 more (39 in all; spec: `docs/PATTERN_ADDITIONS_2026-11-26.md`). The 22 older entries and every published result are unchanged.
- **No overfitting.** Tune on one split, report only held-out numbers. The Teach held-out set is chosen by hash of the item id and never enters training.
- **Gold versus silver.** Only a human's answer is gold. A model's label is silver and is never shown as ground truth.
- **No personal data in outputs.** People are masked. Reports and exports carry no names.
- **Say what is unmeasured.** Every claim in the docs names its evidence or says it has none.

## 12. Read the code in this order

1. `engine/HERMIT.md` — what the engine holds and which readers exist.
2. `engine/server/ptb_app/hermit_reader.py` — how a chat becomes per-message readings.
3. `engine/server/ptb_app/felixa_fem/loud.py` and `felixa_safety/tem.py` — how readings become stages and marks.
4. `owner-dashboard/engine_connector.py` — how the dashboard calls the engine and chooses a reader.
5. `owner-dashboard/teach_reading.py` — the five marks, the order rule, comparing two readings, picking the queue.
6. `owner-dashboard/teach_store.py` and `teach_routes.py` — the teaching data and its API.
7. `owner-dashboard/teach_ingest.py` — upload, masking, windows, two readers.
8. `owner-dashboard/web/teach.js` — the Teach page.
9. `accuracy/train_on_mac/marks_task.py` — the exact marks prompt and parser used for training and scoring.
10. `accuracy/README.md` and `accuracy/results_*.md` — what was measured and how.

## 13. Where we want a second pair of eyes

- **Grooming read-through.** The AI reader now has grooming acts (G01 to G07). How do we test them without real child data? Made-up chats only, and no number is claimed yet.
- **Connecting the tuned model to the engine.** Third reader, or direct adapter? How do we compare it to FEM-derived marks fairly?
- **A better first reader.** Which prompt or model gets E in the right place?
- **EU data location.** Chats read on a Mac outside the EU may not meet a customer's data-location needs.
- **Hardening the upload path.** The engine reads many file types; a second review of the parsers is welcome.
- **Deployment.** The Docker files exist and have never been built into images.

## 14. Glossary

| Term | Meaning |
|---|---|
| FEM | The escalation model. Gives every message a stage S0 to S4. |
| TEM | The toxic and High Risk model. Word lexicon plus detectors. |
| DEM | The de-escalation model. Judges whether a conflict was repaired, levels D0 to D4. |
| S0 to S4 | Escalation stages: calm, tension, hostile incident, conflict, breakdown. |
| Red flag | The first message at stage S3 or higher. |
| Black flag | The message where a chat crosses into High Risk. |
| Reader | The part that turns each message into a structured reading: Ollama, Claude, or the word rules. |
| Candidate | One reader note about one message (behaviours, strength, target, stance). |
| Window | A piece of a long chat, up to 60 messages, cut at pauses of 3 hours. |
| Pattern Library | The named ways messages answer each other (`engine/server/ptb_app/patterns.py`). 39 patterns: 22 older ones and 17 added on 2026-11-26 (12 + 5; new, not validated on real chats). |
| Held-out | Chats fixed as the exam. Never used for training. |
| Silver / gold | A model's label / a human's label. |
| LoRA | A small add-on trained on top of a model, instead of retraining the whole model. |
| Marks task | "Read this chat, answer with T, I, E, Toxic, High Risk." The task Ollama is trained for. |

## 15. Questions engineers ask

**Why the word rules at all?** They always run, need no model, and give a floor to compare the AI readers against. They are weak on mild signs.

**Why two databases?** One promise per file. `hermit.db` can say "no chat text" because chat text lives only in `teach.db`.

**Why is Claude on the upload by default?** The owner decided it. The text goes to Anthropic through the owner's own Claude login, only masked, and only for chats the owner uploads. It is one box and the owner can turn it off.

**Can I run it without Ollama?** Yes. The engine falls back to the word rules, and the Teach queue says so on the screen. A queue needs two different readers to be useful, so use Claude as the second one.

**How do I add a file format?** Add it to the engine's file reader (`filetypes.py`, `parsing.py`), with a test under `engine/tests/`. The dashboard upload uses that reader and needs no change.

**Where do I report a problem?** Open an issue or a pull request on the repository.
