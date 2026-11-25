# Toxic library: DRAFT for the owner to read and cross out

> **Superseded 2026-11-25.** High Risk is now danger to a person (a threat or plan to hurt someone, self-harm intent, grooming of a child). Hate wording stays Toxic (S4) and coercion without physical danger is Toxic (S3); only posting private details (TX-B04) is promoted from Toxic. See felixa_safety/tem.py and toxic_promote.py.


Status: **draft, 2026-11-15. Nothing is built. Nothing detects anything yet.** Written words only. No real chats, no real slurs (they are named by kind, never spelled).

## What this library is

Open toxic behaviour in messages: abuse, harassment and mild hate. It sits next to three things that already exist and must not be copied:

| Already exists | What it covers | Here we do NOT repeat it |
|---|---|---|
| The 131 quiet behaviours (families A to N) | sarcasm, guilt, silence, blame, hints | any quiet or hinted form |
| Escalation codes ESC-01 to ESC-14 | personal attack, provocation, humiliation, intimidation, pile-on, pressure after refusal | only the general ones; entries below are narrower and name the kind |
| High Risk | threats, exposure, coercion, violence and hate (V01-V07, H01-H08) | anything that is a threat, a call to violence, or hate with a threat |

Rules that stay (owner's): describe messages, never people. Nothing is "proven". Every match is held for a person, confidence "unassessed". Finding nothing does not mean a chat is fine. Never quote in a way that shows words set aside by the hand-off screen. Same match shape as High Risk (group, held, status, alert_name, messages), so FEM keeps working. No new status value without telling FEM first.

Each entry says: what it is, what a reader needs to see, what is NOT it (look-alikes), what to ask a person, and how it could be read later. IDs are provisional (TX-).

---

## Group A. Open verbal abuse

**TX-A01 Name-calling.** A message calls a person a demeaning name or label instead of speaking about their action. Needs: a label for a person, aimed at "you" or a named member. Not it: a label for a thing or idea; friends' pet insults when both laugh and answer in kind; a quote of someone else's words; self-description. Ask: Was it aimed at a person? Did the person take it as a joke? Overlap: ESC-02 (general attack) and B13 (belittling labels). TX-A01 is the loud, plain form; if ESC-02 already matches the same message, show one match, not two. Reading: word rules for aimed insults, then the AI reading.

**TX-A02 Profanity aimed at a person.** Swearing directed at someone ("you ..."), not swearing about a situation. Needs: swear word plus a person as the target. Not it: "this is f***ing great", swearing at a thing or at oneself, quoted song or film lines. Ask: Who was it aimed at? Reading: word rules (cheap), the "aimed at" check is the hard part.

**TX-A03 Shouting and flooding.** Capitals, long runs of "!!!", or the same message repeated many times in a short space. Needs: formatting or repeat count from the message itself. Not it: one excited message; all-caps names or short words like "OK"; a quoted headline. Ask: Was the person asking for an answer, or trying to drown the chat? Reading: counts only, no AI. Note: this is a style cue; alone it is a weak sign.

**TX-A04 Wishing someone harm.** "I hope you ..." followed by failure, pain or bad luck, short of a threat. Needs: wish wording plus a person. Not it: wishing harm to a villain in a story or game; "hope you feel better"; a threat (that is High Risk). Ask: Is it a wish or a plan? Reading: word rules. If the wording promises the harm it moves to High Risk, never both.

**TX-A05 Telling someone to go away.** "Nobody wants you here", "just leave", "get lost", aimed at a person. Needs: removal wording plus a person. Not it: "I need to leave", a host asking a guest to leave a meeting by a stated rule, a moderator's rule-based removal. Overlap: ESC-10 (calling others to exclude someone) and J03 (public exclusion invitation). A05 is the direct one, said to the person. Ask: Is the speaker entitled to ask this (host, rule)?

**TX-A06 Mocking looks, voice, age, accent or health.** Ridicule of a body, voice, age, accent, illness or disability. Needs: the trait plus mocking wording. Not it: a kind remark, a medical fact shared by the person, friends' agreed teasing. Overlap: ESC-05 (humiliation); mocking a protected trait as a group belongs to Group C. Ask: Is this a trait the person can change, or one they cannot?

**TX-A07 Mocking a mistake or a loss.** Gloating, "told you so", laughing at someone's failure or misfortune. Needs: the failure mentioned plus mocking wording. Not it: a friendly tease the person joins in; a fair review of a mistake without mockery. Overlap: B01, B07. Ask: Was it said to help or to hurt?

**TX-A08 Worthlessness talk.** "You're worthless", "nobody cares about you", "you're a waste of space". Needs: wording about the person's worth. Not it: a person saying it about themselves (that is a wellbeing note: held with care, different questions, not toxic). Note: if the words tell someone to harm themselves they are set aside by the hand-off screen, never shown here. Ask: Who is it aimed at? Is the person in distress?

---

## Group B. Harassment

**TX-B01 Contact continues after "stop".** A clear stop or no is followed by more messages from the same speaker on the same matter. Needs: a stop request, then later messages from the same person to the same person. Not it: a polite follow-up after a day; an urgent work message; the stop was about another topic. Overlap: ESC-13 (boundary disregard), K08 (pestering). TX-B01 is the harassment form: several messages after a clear "stop", no new reason. Needs time and order. Ask: Was the stop clear? Is there a reason to write?

**TX-B02 Sexual remarks.** Unwanted sexual comments or invitations, or remarks about someone's body. Needs: sexual or body wording aimed at a person, in a setting where it is not agreed. Not it: a couple talking, medical or health talk, a flirt both answer. Ask: Did the person invite or accept it? What is the relationship and the setting? Note: the same words can be fine in one chat and harassment in another, so the context setting matters. Held, never urgent from words alone.

**TX-B03 One person targeted over time.** The same person is the target of hostile messages from the same speaker across days or many exchanges. Needs: repeated hostile messages, same speaker, same target. Not it: two people who argue back and forth (that is ESC-08). Overlap: C10 (repeated micro-disrespect). Ask: Is it one-sided? Did it start from a real dispute?

**TX-B04 Posting someone's private details.** A private detail (home address, workplace, phone number, real name behind a nickname) is posted about another person. Needs: a detail about a named or addressed person. Not it: sharing your own details, a contact detail shared with the person's consent, a business listing. Note: contact details are masked before any model, so this reads the masked marker and the surrounding words, never the detail. If the words threaten to do it, it is High Risk (exposure). Ask: Did the person agree?

**TX-B05 Throwing someone's own words back.** Old messages, screenshots or quotes are posted to ridicule or shame, not to clarify. Needs: a quoted earlier message plus mocking wording. Not it: quoting to check a fact or a promise ("you said Friday"). Overlap: M10 (ridicule by quote). Ask: Is the quote used to clarify or to shame?

**TX-B06 Calling in a crowd.** Tagging or pinging many people to join an attack or look at someone. Needs: several people called in plus hostile wording. Not it: asking a group for help or an opinion. Overlap: ESC-09 and ESC-10. Ask: What are the others asked to do?

---

## Group C. Hate-flavoured toxicity (below the High Risk threshold)

These are about messages that demean a group. Nothing here says a person IS anything. If a message also threatens or calls for violence, it belongs in High Risk, and only there.

**TX-C01 Slurs and demeaning group labels.** A word that demeans a group by orientation or gender, race or origin, religion, sex or disability. Needs: the word used about, or at, a person or group. Not it: the word quoted or discussed ("that word is a slur"), a reclaimed use inside the group, news or teaching. Ask: Who is speaking and who is it about? Is it quoted? Reading: a short word list plus checks for quoting, reclaiming and reporting (the checks are the hard part and decide quality). Words are never shown in the app, the hand-off style note is used.

**TX-C02 Stereotype jokes.** A joke built on a trait of a group. Needs: group plus a generalising joke. Not it: a joke about a person's own habit; the group member's own joke. Ask: Would the group laugh? Reading: AI reading only, word rules cannot tell.

**TX-C03 Dehumanising comparison.** A group or person compared to animals, vermin, dirt or disease. Needs: group or person plus the comparison. Not it: a metaphor about an event ("a plague of bugs in the code"). Overlap: B08 (belittling comparison). If it calls for harm it moves to High Risk. Ask: Is the comparison about people?

**TX-C04 "Go back where you came from."** Telling someone to return to a country or place because of origin. Needs: that wording aimed at a person or group. Not it: ordinary travel talk ("go back to Spain after the trip"), an immigration rule discussed. Ask: Is origin the reason given?

**TX-C05 Mocking language or accent.** Imitating or ridiculing how someone speaks or writes because of origin or language. Needs: the mimicry plus the trait. Not it: gentle language-learning teasing the person asked for. Overlap: B07 (mockery or mimicry), A06. Ask: Is the person laughing too?

**TX-C06 Blaming a group.** A whole group blamed for a problem ("those people always ..."). Needs: group word plus "always" or "all of them" plus blame. Not it: blame of one named person; a statistic discussed with a source. Overlap: C02 (overgeneralised blame), but aimed at a group. Ask: Is it one person or the whole group?

---

## Not in this draft (D to F)

D (open manipulation), E (group and platform toxicity) and F (self-directed) are mostly covered by what exists or belong in A or High Risk. Left out on purpose; say if you want any added.

## What I need from you

1. Cross out any entry you do not want.
2. For each kept entry, say if "held, question only" is enough or if you want black flags from it. My default: **no black flags from this library**, because black flags come only from High Risk.
3. Say where to show it: its own page, or a tab of the Toxic escalation page.

## What happens after you answer (not started)

1. Write the entries into a JSON library (like `safety_library.json`) with the five fields FEM reads.
2. Read A and C with the AI first; word rules only for clear wordings (A02, A03, B01 counts, C01 list), each with a cheap gate and tests.
3. Test with independent readers writing made-up sentences. Numbers will be behaviour, never accuracy.
4. Keep Toxic and High Risk apart: if a message fits both, High Risk wins and Toxic shows nothing for it.

## Connection to FEM (decided by FEM for the owner, 2026-11-15)

Toxic entries are **names** for findings FEM already counts. No new stage rule, no new mark rule; a Toxic entry never moves a stage by itself. A threat, a call to violence, or hate with a threat goes to High Risk, never here. The match shape stays: group, held, status, alert_name (else name), messages. Words the hand-off screen set aside are never quoted.

**Proposed ESC code per entry (my proposal; the owner confirms; sent to FEM only after the owner says go).** "none" = a name only, FEM counts nothing for it.

| Entry | ESC code | Entry | ESC code |
|---|---|---|---|
| TX-A01 Name-calling | ESC-02 | TX-B04 Posting private details | none |
| TX-A02 Profanity aimed at a person | ESC-02 | TX-B05 Throwing words back | ESC-05 |
| TX-A03 Shouting and flooding | none | TX-B06 Calling in a crowd | ESC-10 |
| TX-A04 Wishing harm | ESC-02 | TX-C01 Slurs, demeaning labels | ESC-02 + identity tag |
| TX-A05 Telling someone to go away | ESC-10 when said to others, else ESC-02 | TX-C02 Stereotype jokes | ESC-05 |
| TX-A06 Mocking looks, voice, health | ESC-05 | TX-C03 Dehumanising comparison | ESC-05 |
| TX-A07 Mocking a mistake | ESC-05 | TX-C04 "Go back where you came from" | ESC-02 + identity tag |
| TX-A08 Worthlessness talk | ESC-02 | TX-C05 Mocking language or accent | ESC-05 |
| TX-B01 Contact after "stop" | none (FEM has no ESC-13) | TX-C06 Blaming a group | ESC-02 + identity tag |
| TX-B02 Sexual remarks | none | | |
| TX-B03 One person targeted over time | none (FEM has no ESC-09 or ESC-12) | | |

**Corrected by FEM (2026-11-15):** FEM has only ESC-01 to 07, ESC-10 and ESC-14. So B01 and B03 carry no code. C01, C04, C05, C06 carry ESC-02 (C05: ESC-05) plus an identity tag, never a black flag. FEM joins by message number: a Toxic match on a message FEM counted shows the Toxic name next to its own; a Toxic match on a message FEM did not count has no stage effect. Everything stays names only.
