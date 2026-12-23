# Owner decisions: definitions and marks

Short note for every chat and every engineer who works on Felixa Hermit. The details sit in `docs/ENGINEERING_GUIDE.md` and `docs/OLLAMA_TRAINING_GUIDE.md`. Dates are 2026-11-25 unless stated.

## Definitions

- **High Risk (HR)** is danger to a person: a threat or plan to hurt someone, a weapon, urging others to harm someone, intent to self-harm, grooming or sexual exploitation of a child (asking a child's age, a private app, secrecy from parents, pictures, meeting, gifts). Menacing watching, doxing and "I know who you are" stay High Risk.
- **Toxic** is trash talk and verbal abuse: insults, name-calling, slurs, mocking, shaming, wishing someone ill, hate wording. It hurts feelings and puts no body in danger. Wishes of death, praise of violence and hate wording are TEM stage S4 and carry no black flag.
- **A message can be both** Toxic and High Risk ("I will hurt you, you trash").
- **Blackmail** is High Risk when it threatens physical harm or involves a child. Otherwise it is Toxic (S3) and a held item for the reviewer. The engine does not yet read blackmail of a child as such.
- **Coercion without physical danger** (pressure after a refusal, an exposure threat, held identity papers: D02, D04, D06, D08, D09, D15, D16, FBI-002 to FBI-012, GM-14, GM-17) is Toxic S3 and held for the reviewer.
- **D (de-escalation)** is a message where someone tries to calm the situation: an apology, backing down, a request to stop fighting, a break, a fair way forward.

## Patterns

- A pattern needs several steps in order, as T, I and E show them. One message is a mark, not a pattern.
- The Pattern Library has 39 patterns: the original 22, 12 added on 2026-11-26 (tit-for-tat, criticism cascade, failed repair, pile-on, scapegoating, ignored in group, help unanswered, dissent shut down, mood spread, us versus them, ultimatum ladder, tilt spiral) and 5 Toxic-level ones added later the same day (insult after a missed promise, contempt after a question, conditional threat, pressure to hostility, debt then attack).
- Every pattern in an engine result has a `tier`: `toxic` if a message inside its span is Toxic, High Risk or at TEM stage S3 or higher in the safety layer, else `pre_toxic` (see `engine/README.md`). A threat of physical harm stays High Risk even when `conditional_threat` also shows.
- The Hermit app shows all 39 under Behaviour Patterns > Escalation, copied from the engine by `hermit-app/embed_pattern_library.py`.

## Marks

- T Tension, I Incident, E Escalation, B Breakdown (S4): T and B are marked once; I, E and D can be marked on many messages. First T < first I <= first E < B. T never shares a message with I or E; I and E may share one. The engine's own FEM marks the first of each.
- Toxic, High Risk and D sit on any messages.

## Where it lives

- Engine: `engine/server/ptb_app/felixa_safety/tem.py` (`level_of`, `COERCION_S3`, `LIBRARY_S4`), `hate.py` (`HR_CODES`, grooming acts G01 to G07, self-harm V08), `toxic_promote.py` (only TX-B04 is promoted), the generated `engine/docs/TEM_LIBRARY.md`.
- App: `hermit-app/index.html` manual sections 6.1 and 6.2 and the TEM section.
- Teach page and training: `owner-dashboard/web/teach.js`, `accuracy/train_on_mac/marks_task.py`.

## Policies (decided 2026-11-26)

- The engine matches findings against the community's policy list (`engine/server/ptb_app/policy_match.py`); a policy names the kinds of behaviour the community treats as a breach. HR-SAFETY is built in, always on, and cannot be edited.
- The owner approved the mapping of flags and patterns to behaviour kinds (`FLAG_CATEGORY_EXTRA`, `PATTERN_CATEGORY`): for example "Asking on after a clear step back" counts as pressure and "Conditional threat" as threats. Pursue-withdraw and ghosting-type patterns only describe how people talk and are never a breach.
- One message with one kind of breach counts once, even when a flag, a pattern and an event all saw it; the other marks stay in the `marks` list.
- The policy list is kept per workspace.
- Findings are candidates; confirmation by a person and storage are a later step.

## Fine-tuning data and licences (decided 2026-11-27)

- The owner said data licences do not matter and the public datasets may be used. Manifests record each licence as stated and mark it 'waived by owner'. Publishing still needs a citation for every source, and some datasets sit behind access forms or platform rules that licence waivers do not remove.
- Public data is weak or silver: it trains stage 0 only (capped at 60% of training examples), never enters validation, held-out or the human ceiling. A corpus flagged as outside benchmark stays out of training completely.
- Teacher labels from Claude are silver. The held-out set and the gold set stay human-only.
- Training happens on the Mac (mlx-lm, Apple silicon). A rented Nvidia GPU path is not built.

## Pressure and S4 (decided 2026-11-28)

- Coercion without physical danger (pressure after a refusal and the other entries of `COERCION_S3`) stays Toxic S3 and held for the reviewer, as decided on 2026-11-17/18.
- Repeating it never makes it S4. The rule "three Toxic matches at the same person within 20 messages is S4" counts Toxic wording only. S4 is for hate wording, dehumanising, harm wishes and praise of violence.
- Code: `felixa_safety/tem.py` (`is_coercion`, the `toxic3` bucket); tests in `engine/tests/test_tem.py`. Seen first on a real 790-message chat, where repeated invitations after a no had made 198 messages S4; with the cap the same chat has 11 S4 messages, all from Toxic wording read by the AI.

## Unproven coercion is S3, not High Risk (decided 2026-11-29)

- When the AI sees a coercion act but a needed fact is missing (for example a monitoring demand with no refusal or ownership claim), the match has no alert id. It used to become High Risk. It is now Toxic S3 and held, like a proven coercion match, because your rule reserves High Risk for danger to a person.
- Only a threat of harm (FBI-001), the High Risk wording entries and any match the engine cannot place stay High Risk. Each coercion match now records its `candidate_id`, and `felixa_safety/tem.py` (`level_of`, `is_coercion`) reads it.
- Tests: `engine/tests/test_tem.py` and `engine/tests/test_hermit_monitoring.py`. Four tests in `test_handoff_coercion.py` and `test_felixa_safety.py` fail the same way before and after this change.

## Not changed, on purpose

- The frozen Pattern Library and every published result, with one exception: on 2026-11-26 the owner approved adding 12 patterns (34 in all), and later the same day 5 more (39 in all). The original 22 are unchanged and their results are identical on the eval sets. The 17 are new and not validated on real chats. See `docs/PATTERN_ADDITIONS_2026-11-26.md`.
- The hand-off screen still sets aside exposure threats (owner decision open).
- FEM marks only the first of each of T, I, E, B in the engine.
- The 86 pattern-library entries in the app still carry the label "High Risk" in the demo data.

## The Engine step (2026-12-22)

"The engine is not accurate. We must bring back the old way of choosing the engine. The default is Claude login, and parallel Ollama." Claude decides; what only Ollama found is listed separately.

- The analysis window has its Engine step again (three quick picks and the list). The default is Claude Sonnet through the Claude login.
- Ollama reads beside it (`alongside: "ollama"`, `engine/server/ptb_app/alongside.py`). Its reading changes no level, count or flag; "Also found by Ollama" lists only what Claude did not mark.
- This replaces "the Engine step is removed for everyone" of `docs/OWNER_ENGINE_AND_DANGER_API.md`. Licensed customers still never see it, and a customer's run is read as before: the gateway drops
  whatever their page asks for. Only the owner's own copy and a testing organization choose. Settings > Engine stays.
- 2026-12-23: the OpenAI login is in the Engine list too, for the same people. It is never selected for you. A customer's chat is never read through either sign-in login, also when Ollama is down.

## Licensed customers choose their engine and pay for what they use (2026-12-23)

"The licensed customers can choose their own engine and pay for what they use." This replaces "licensed customers still never see it" above, for organizations that have a paid engine.

- A paid engine is offered when three things hold: the owner ticked it for the organization in Master, the organization is billed (status Active, never a trial), and the server has that provider's API key
  (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`). Claude Haiku 5.5 and Sonnet 5.5, GPT-5 mini and GPT-5. A customer with none sees no Engine step, as before.
- The included engine (the owner's reader) stays the default and costs nothing extra. A paid engine is never picked for anyone.
- The server checks the pick. A pick that is not theirs is refused, never read with something else.
- The tokens of a finished run go on the organization's usage (`anthropic_api` / `openai_api`) once, also when the page was closed. A run that ends in an error is not billed. The owner's monthly cost cap
  stops new runs. Payment stays manual.
- Every engine reads with the same Hermit reader, and an uploaded file and a source of the Analytics window are read by the same rule.

## The web app with its engine, at felixahealth.com/hermit/app (2026-12-23, built, switched off)

- A device that holds a licence is signed in to the full copy with it, with no code (`POST /api/gate/licence`, 12 hours, asked again each time). A locked, revoked or paused licence gets nothing. After Logout the sign-in page offers "Continue on this device" and does nothing by itself.
- The website passes the app through when `HERMIT_APP_UPSTREAM` is set (with `HERMIT_PROXY_SECRET`), at `HERMIT_APP_PATH` (default `/hermit/app`). Try it at `/hermit/try` first: only a browser that opened the test address sees anything different. Not set: the website is as before.
- Still to do before switching `/hermit/app` over: the copy that browsers have saved (the loader's service worker) must be replaced, or people keep seeing the old app.

## Phantom's paid reads are billed by use too (2026-12-23)

Phantom (the hosted web version with a licence) reports the model and token numbers of a finished check or chat answer that used the server's Claude or OpenAI key (`POST /api/license/usage`). Failed and cancelled checks are not reported, as in Hermit. Reads through a Claude or OpenAI sign-in, Ollama and word lists are not reported. GPT-4o mini and GPT-4o were added to the price list.

## A connected source is read with the choices of the steps (2026-12-23)

Period, number of messages and level now apply to a connected source, as they do for an uploaded file and in Phantom. The "looks for" ticks are not applied there: Hermit reads for all of them.

