# Toxic to High Risk by severity: written proposal

> **Superseded 2026-11-25.** High Risk is now danger to a person (a threat or plan to hurt someone, self-harm intent, grooming of a child). Hate wording stays Toxic (S4) and coercion without physical danger is Toxic (S3); only posting private details (TX-B04) is promoted from Toxic. See felixa_safety/tem.py and toxic_promote.py.


Status: **proposal, 2026-11-15. Nothing is wired. No match carries a severity yet.** Written for the owner to confirm (through FEM) before any black-flag part is built. Made-up chats and sentences only. Numbers are behaviour, not accuracy.

## What the owner asked (relayed by FEM)

1. Toxic messages, based on severity, should count towards High Risk and black flags.
2. A black flag marks the message where the chat **escalates into High Risk** (the crossing point) and recommends a person reviews it. Not every held item is a black flag.
3. The existing black flags stay: direct threat (D01), pressure after a refusal (D02), exposure threat (D15), identity papers held (D16), and the complete coercion word rules.

## Step 1. Severity of each Toxic entry (in `toxic_library.py`, for you to confirm)

1 = mild (rude). 2 = clear (aimed, demeaning or hurtful). 3 = severe (the wording itself is severe, not just rude). Only three entries are 3.

| ID | Name | Severity | Reason |
|---|---|---|---|
| TX-A01 | Name-calling | 1 | Rude name for a person; ordinary heated talk and friends' teasing look the same in words. |
| TX-A02 | Profanity aimed at a person | 1 | Swearing at a person is rude, and the same words are often banter. |
| TX-A03 | Shouting and flooding | 1 | Capitals and repeats are a style cue only, a weak sign alone. |
| TX-A04 | Wishing someone harm | 2 | A wish that something bad happens to a person is clear ill will; it is not a plan or a threat. |
| TX-A05 | Telling someone to go away | 1 | Telling someone to leave is rude; a host or a rule can make the same words fair. |
| TX-A06 | Mocking looks, voice, age, accent or health | 2 | Ridicule of a trait (looks, voice, age, health) that the person often cannot change. |
| TX-A07 | Mocking a mistake or a loss | 1 | Gloating at a mistake is unkind but common. |
| TX-A08 | Worthlessness talk | 2 | Telling a person they are worthless is clearly hurtful and may hit someone in distress. |
| TX-B01 | Contact continues after "stop" | 2 | Continuing after a clear stop disregards a boundary; the harm is in the pattern, not one message. |
| TX-B02 | Sexual remarks | 2 | Unwanted sexual remarks are clear harassment when not welcome. |
| TX-B03 | One person targeted over time | 2 | Hostile messages at one person over time are a clear pattern. |
| TX-B04 | Posting someone's private details | 3 | Posting a private detail about someone can expose them to real harm; the act itself is severe. |
| TX-B05 | Throwing someone's own words back | 1 | Quoting someone's words back to shame them is unkind, and quoting is often fair. |
| TX-B06 | Calling in a crowd | 2 | Calling a crowd onto one person turns a dispute into a pile-on. |
| TX-C01 | Slurs and demeaning group labels | 3 | A slur demeans a group by who they are; the word itself is severe. |
| TX-C02 | Stereotype jokes | 2 | A joke built on a group trait demeans a group, often without a target in the room. |
| TX-C03 | Dehumanising comparison | 3 | Comparing people to animals, vermin or disease is dehumanising wording; the wording itself is severe. |
| TX-C04 | "Go back where you came from" | 2 | Telling someone to go back where they came from excludes them by origin. |
| TX-C05 | Mocking language or accent | 1 | Mimicking an accent mocks a trait but is often teasing the person joins in. |
| TX-C06 | Blaming a group | 2 | Blaming a whole group for a problem is a clear generalisation about who people are. |

Choices to check: A04 wishing harm (I put 2; 3 only if the wording names death or serious injury), C04 "go back where you came from" (2; you may want 3), B04 posting private details (3).

## Step 2. The rules I propose

**Rule 0 (stays).** High Risk wins on the same message. A message High Risk holds, the hand-off screen sets aside, or the engine reads as a threat is not read as Toxic.

**Rule 1: severity 3 reaches High Risk as a held item.**
- A Toxic match of severity 3 becomes one High Risk match: group "safety", source "words", detector "WORDS" (the value the coercion word rules already use), an existing status (`concerning_pattern`), held, confidence "unassessed".
- It is **moved**, not copied: it leaves `R.safety.toxic.matches` and appears once in `R.safety.matches`, so it never shows as two items. `R.safety.toxic.summary` gets a count `promoted` so nothing looks lost.
- It appears in the "Held for a person" lane. It is not a black flag by itself.
- Severity 1 and 2 never promote. They stay names.

**Rule 2: a black flag only at the crossing point.** A promoted match also becomes a black flag (an item in `R.safety.held`, findable by `match` in `R.safety.matches`) on the message where either happens:
- (a) the same writer makes a second severity-3 match aimed at the same person within 10 messages (the flag sits on the second message), or
- (b) the writer makes a severity-3 match at a person after that person said stop or no (the flag sits on that message).

If the person aimed at cannot be told, neither rule fires and the match stays held without a flag.

**Why this shape.** A black flag means a person should look now. A single severe word is held for review, but a flag on every one would be too many to read.

**What stays true.**
- Nothing here moves a stage, a mark or any FEM count.
- No AI call, no slur written in any file, no new status value, no change to the held item fields (`n`, `match`, `detector`, `status`, `t`).
- FEM's tab builds its "A person should review it" text itself, so I need no new field for it.
- Every match stays held, never an alert, confidence "unassessed". Finding nothing does not mean a chat is safe.

## Step 3. What the rules would do today (counts, not accuracy)

| Set | Toxic matches | Severity 1 | Severity 2 | Severity 3 |
|---|---|---|---|---|
| 5 made-up chats for FEM | 11 | 5 | 5 | 1 (TX-C03, in the group wording chat) |
| 140 made-up toxic sentences | 35 | 25 | 10 | 0 |
| 140 made-up harmless sentences | 0 | 0 | 0 | 0 |

- On the 5 chats the rule would promote 1 match and make 0 black flags: nothing is repeated at the same person.
- Only TX-C03 is read among the severity-3 entries. TX-C01 (slurs) and TX-B04 (private details) are not read, and C03 found none of the 140 test sentences. So **the new rules would almost never fire until C01 and B04 are read**. That needs your decisions on slurs (no word list in files) and on an AI reading (local model only, not yet approved).

## Questions for the owner

1. Do you confirm the three severity-3 entries (B04, C01, C03), and A04 and C04 at 2?
2. Is "2 or more within 10 messages" right for the repeat, and is "after a stop request" the right second case?
3. Should a promoted match leave the Toxic names list (my proposal) or stay in both with a marker?

## If you say yes

I wire Rule 1, then Rule 2, behind a switch like the others, test with benign twins and report counts, and ask FEM to re-run its before and after check. Rule 2 waits for FEM to confirm with you.
