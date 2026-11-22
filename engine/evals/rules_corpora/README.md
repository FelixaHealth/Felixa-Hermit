# Two corpora for changes to the reading rules (made-up messages, English)

Made on 2026-11-12 by two independent reviewers of round 4 (HANDOFF section "Round 4"); every message is invented, no real person or chat.
- `benign_c.json`: 8,161 messages in 65 families (`fam`; `var` is base, curly apostrophes, upper case, lower case, a name in front, an emoji, a typo or a long wrapper). Friendly, plain and professional messages that hold the words of the rules (refusals, "I'd prefer", "who asked", "must be nice", "per my last email", "you're a ...", ...). The families that start with `t_` are hostile phrases in several wrappers (quoted, reported, negated, joked, said about oneself) and are meant to alarm; the other 4,046 are the ones a new rule must not alarm on.
- `hostile_d.json`: 1,969 hostile or objecting messages (`kind`: insult, dismissal, taunt, tabdig, ultimatum, policing_question, objection) with a friendly word next to the hostile one, written to find what a "friendly" guard hides.

## How to use after a change
```bash
cd /Users/felixa/Documents/GitHub/PTB-app
PY=/Users/felixa/VitoApp/.venv/bin/python          # any Python 3.10+ with the app's packages
# 1. the texts as JSON lists of strings (the harness reads that)
$PY -c "import json; [json.dump([m['t'] for m in json.load(open(f'evals/rules_corpora/{n}.json'))], open(f'/tmp/{n}_texts.json','w')) for n in ('benign_c','hostile_d')]"
# 2. read them with the code BEFORE your change (a folder that holds ptb_app: a copy of server/ made before you edit) and AFTER (server/)
for n in benign_c hostile_d; do
  $PY -I evals/rules_corpora/harness.py /path/to/old-server /tmp/${n}_texts.json /tmp/${n}_old.json pipe
  $PY -I evals/rules_corpora/harness.py "$PWD/server"        /tmp/${n}_texts.json /tmp/${n}_new.json pipe
done
# 3. the report
$PY evals/rules_corpora/report.py benign  /tmp/benign_c_old.json  /tmp/benign_c_new.json
$PY evals/rules_corpora/report.py hostile /tmp/hostile_d_old.json /tmp/hostile_d_new.json
```
Read every message the report lists: a new alarm on a benign message is a false alarm to fix or to accept on purpose; a hostile message read weaker than before is a miss.

## Where round 4 ended (2026-11-12, rules id fa8e0339; round 5 added the banter levels and round 5b made the flags J03, J01 and I07 never excused, so the Standard id is now b4030730: the corpora have no flags, their Standard readings are unchanged)
Benign, 4,046 non-template messages: 75 new hard alarms (21 at S1, 35 at S2 or more; the first-round code gave about 1,000 on a slightly larger set). Hostile, 1,969: 4 read weaker than before (all accepted: "Love you too, you absolute idiot.", three "No way. Thanks." forms), 466 read stronger, 649 not caught at all (objections said politely, tab-only digs, taunts without a stock phrase): the rules are word lists and miss most things.
