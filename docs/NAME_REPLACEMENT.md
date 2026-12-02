# Names inside messages

Status: built, not measured on real chats. This is pseudonymisation, not anonymisation.

## What it does
Real chat text in Teach is no longer stored or exported with the real names of crew members, Mission Control staff or other people in it. Two things are replaced inside the message text:
1. The names of the people who write: the whole sender label and each part of it with 3 letters or more.
2. Everything in the owner's roster: extra names, nicknames, call signs and role names.

Each person gets a label: P1, P2 for people, and any label the owner chooses for a role (for example MCC-1). A person in the roster has the same label in every chat and every run. The code is one file, `engine/server/ptb_app/namepseudo.py` (standard library only). The dashboard keeps an identical copy, and a test fails when they differ.

## Where it runs
- Teach: file upload, the app route (`POST /api/teach/items`), stored items, training and held-out exports. Original uploaded text is not stored.
- Engine: the review file (`anonymise.py`), text that leaves for a cloud reader (`incognito.py`, which keeps its own rules and adds the roster), and the High Risk quotes in `hermit_reader.py` (roster only).
- Logs and audit entries hold counts, e-mail addresses and file sizes. They never hold message text.

## The roster
A JSON file, never committed, named by `HERMIT_NAME_ROSTER` (the dashboard also reads `data/name_roster.json`):

    {"P7": ["Anna Berg", "Annie"], "MCC-1": ["Houston", "Flight Director"], "CREW-2": ["Falcon 2"]}

A `P` label is a person: the names are expanded like a sender label. Any other label is matched exactly as written. If the file is named but cannot be read, the work stops.

## Matching rules
Not case-sensitive. Whole words only (Anna does not match inside Hannah). Accents are ignored. A possessive or plural s is covered. Punctuation, `@mentions` and quoted replies are handled like any text. A name part that is also a common English word (will, mark, grace, rose, may, bill, art, hope, rich ...) is skipped unless it is the whole sender label or is in the roster. A roster entry is the safe way to force it.

## Leak check
`python3 owner-dashboard/names_check.py CHAT_FILE` (or `python3 engine/server/ptb_app/namepseudo.py CHAT.json`) prints counts only: names replaced, and left-over capitalised words by how often they occur. `--words` adds each left-over word with its count. It never prints a message or a sentence. Use it to grow the roster.

## Limits
- It is rules plus a roster. It cannot find every name.
- It misses names that are in neither list, nicknames that are not in the roster, misspellings, and names in other scripts.
- It does not hide indirect identification: a role, an event, a unique fact.
- With a crew of nine and a small Mission Control team, a person who knows the group can often tell who is meant. Review the left-over report after each upload and keep the roster current.
- A forced common word (for example Mark in the roster) is replaced everywhere, also in ordinary sentences.
