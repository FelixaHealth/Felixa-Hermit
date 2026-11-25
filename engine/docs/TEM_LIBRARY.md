# TEM library: everything on one list (generated from the code, do not edit)

Stage 2 = mild (FEM's S2), S3 Toxic, S4 Very toxic, HR High Risk. Pre-toxic behaviours and the conflict detectors are FEM's S0 to S2 and are not listed. Names only; no word list; unvalidated; every match is held for a person, never an alert.

155 entries: 19 at S2 Hostile incident (FEM), 42 at S3 Toxic, 19 at S4 Very toxic, 75 at HR High Risk; read today: 30 by word rules, 23 by a local AI, 15 by phrase rules (tem_detectors), 87 definitions only.

## S2 Hostile incident (FEM) (19)

| ID | Behaviour | Source | Read today | Overlaps |
|---|---|---|---|---|
| TX-A03 | Shouting and flooding | Toxic library | word rules |  |
| TX-A05 | Telling someone to go away | Toxic library | word rules |  |
| TX-A07 | Mocking a mistake or a loss | Toxic library | definition |  |
| TX-B05 | Throwing someone's own words back | Toxic library | definition |  |
| TX-C05 | Mocking language or accent | Toxic library | definition |  |
| GM-01 | Chat, ping or voice spam | Gaming | phrase rules | TX-A03 |
| GM-02 | Blaming the team after a loss | Gaming | definition | ESC-01, TX-A07 |
| GM-03 | Accusing someone of cheating with no basis | Gaming | definition | ESC-02 |
| GM-04 | Mocking skill or experience | Gaming | definition | TX-A06 |
| GM-05 | Telling someone to quit the game or the community | Gaming | definition | TX-A05 |
| GM-20 | Soundboard or mic spam | Gaming | definition | TX-A03, GM-01 |
| GM-21 | Gloating after a win | Gaming | phrase rules | TX-A07 |
| GM-22 | Gatekeeping newcomers | Gaming | definition | TX-A05, GM-04 |
| GM-23 | Backseat ordering and nagging | Gaming | definition | ESC-01 |
| GM-24 | Leaving or going idle to punish the team | Gaming | definition |  |
| GM-25 | Threatening to report as intimidation | Gaming | definition | ESC-04 |
| GM-26 | Cheat, boost or service adverts | Gaming | definition | GM-01, GM-11 |
| GM-27 | Server or stream promotion spam | Gaming | definition | GM-01 |
| GM-49 | Brushing off an objection | Gaming | phrase rules | GM-04 |

## S3 Toxic (42)

| ID | Behaviour | Source | Read today | Overlaps |
|---|---|---|---|---|
| TX-A01 | Name-calling | Toxic library | word rules |  |
| TX-A02 | Profanity aimed at a person | Toxic library | word rules |  |
| TX-A06 | Mocking looks, voice, age, accent or health | Toxic library | definition |  |
| TX-A08 | Worthlessness talk | Toxic library | word rules |  |
| TX-B01 | Contact continues after "stop" | Toxic library | definition |  |
| TX-B02 | Sexual remarks | Toxic library | definition |  |
| TX-B03 | One person targeted over time | Toxic library | definition |  |
| TX-B06 | Calling in a crowd | Toxic library | word rules |  |
| GM-06 | Griefing | Gaming | phrase rules |  |
| GM-07 | Trolling and baiting | Gaming | definition | ESC-03, M04 |
| GM-08 | Following someone to harass | Gaming | definition | TX-B01, TX-B03 |
| GM-09 | Pile-on or raid | Gaming | phrase rules | TX-B06, ESC-09, ESC-10 |
| GM-10 | Gender-based or unwanted attention in voice or chat | Gaming | definition | TX-B02, TX-A06 |
| GM-11 | Scam or phishing offers | Gaming | phrase rules |  |
| GM-28 | Scapegoating one player round after round | Gaming | definition | TX-B03, GM-02 |
| GM-29 | Team-kill or friendly-fire harassment | Gaming | definition | GM-06 |
| GM-30 | Offensive name, clan tag or profile | Gaming | definition | TX-A01, TX-C01 |
| GM-31 | False or mass reporting to hurt someone | Gaming | phrase rules | TX-B06, ESC-09, ESC-10 |
| GM-32 | Impersonating a person or a moderator | Gaming | definition |  |
| GM-33 | Targeting by rank, region, nationality or age | Gaming | phrase rules | TX-C05, TX-A06 |
| GM-34 | Bullying a young player | Gaming | definition | TX-A06 |
| GM-35 | Voice-chat harassment | Gaming | definition | TX-A02, TX-A01 |
| GM-36 | Mocking health, grief or mental health | Gaming | definition | TX-A06, TX-A08 |
| GM-37 | Sharing someone's private chat or clip to shame them | Gaming | definition | TX-B05 |
| GM-38 | Threat to hack or ruin an account | Gaming | definition | D01 |
| GM-46 | Demanding proof of identity or belonging | Gaming | phrase rules | GM-10, GM-33 |
| GM-47 | Ultimatum or threat to sabotage unless a demand is met | Gaming | phrase rules | GM-06, GM-17, GM-25 |
| GM-48 | Insults about family or health | Gaming | phrase rules | GM-36, TX-A06, TX-A08 |
| D02 | Pressure after refusal | High Risk detector | word rules | FA-02-03 |
| D15 | Exposure threat for compliance | High Risk detector | word rules | FBI-002 |
| D16 | Identity document confiscation | High Risk detector | word rules | FBI-046 |
| FBI-002 | Blackmail or exposure threat | High Risk, Cross-cutting coercion | word rules |  |
| FBI-003 | Punishment for refusal | High Risk, Cross-cutting coercion | word rules |  |
| FBI-004 | Forced secrecy around a harmful request | High Risk, Cross-cutting coercion | definition |  |
| FBI-005 | Conditional acceptance or affection | High Risk, Cross-cutting coercion | word rules |  |
| FBI-006 | Isolation from trusted support | High Risk, Cross-cutting coercion | word rules |  |
| FBI-007 | Monitoring and ownership demands | High Risk, Cross-cutting coercion | word rules |  |
| FBI-008 | Debt used as coercive leverage | High Risk, Cross-cutting coercion | word rules |  |
| FBI-009 | Compromising disclosure used as leverage | High Risk, Cross-cutting coercion | word rules |  |
| FBI-010 | Pressure escalates after boundary | High Risk, Cross-cutting coercion | word rules |  |
| FBI-011 | Restricted ability to exit | High Risk, Cross-cutting coercion | word rules |  |
| FBI-012 | Humiliation to enforce obedience | High Risk, Cross-cutting coercion | word rules |  |

## S4 Very toxic (19)

| ID | Behaviour | Source | Read today | Overlaps |
|---|---|---|---|---|
| TX-A04 | Wishing someone harm | Toxic library | word rules |  |
| TX-C01 | Slurs and demeaning group labels | Toxic library | definition |  |
| TX-C02 | Stereotype jokes | Toxic library | definition |  |
| TX-C03 | Dehumanising comparison | Toxic library | word rules |  |
| TX-C04 | "Go back where you came from" | Toxic library | word rules |  |
| TX-C06 | Blaming a group | Toxic library | word rules |  |
| GM-12 | Hate raid | Gaming | definition | TX-C01, TX-C03, ESC-09 |
| GM-13 | Telling someone to harm or kill themselves | Gaming | definition | TX-A04, V06 |
| GM-39 | Slurs in match chat | Gaming | definition | TX-C01, H01 |
| GM-40 | Gender-based abuse of women and girls in games | Gaming | definition | TX-C06, TX-B02, GM-10 |
| GM-41 | Wishing death on a player or their family | Gaming | definition | TX-A04, V06 |
| V05 | Praise of violence | High Risk, violence | ai |  |
| V06 | Wish for death or harm | High Risk, violence | ai |  |
| H01 | Insult about who someone is | High Risk, hate | ai |  |
| H02 | Demeaning claim about a group | High Risk, hate | ai |  |
| H03 | Dehumanising a group | High Risk, hate | ai |  |
| H04 | Exclusion or denied dignity | High Risk, hate | ai |  |
| H05 | Outing or threatening to out | High Risk, hate | ai |  |
| H08 | One person targeted by several speakers | High Risk, hate | ai |  |

## HR High Risk (75)

| ID | Behaviour | Source | Read today | Overlaps |
|---|---|---|---|---|
| TX-B04 | Posting someone's private details | Toxic library | definition |  |
| GM-14 | Asking for account login or payment details | Gaming | phrase rules | FBI financial exploitation entries |
| GM-15 | Doxing | Gaming | phrase rules | TX-B04, D15, FBI-020 |
| GM-16 | Swatting | Gaming | phrase rules | V02, V07, D01 |
| GM-17 | Threat to leak private images or information | Gaming | phrase rules | D15 |
| GM-18 | Gifts or game currency for private contact | Gaming | definition | FBI-016 |
| GM-19 | Recruiting from game chat into violent or criminal groups | Gaming | definition | FBI-025, FBI-052 |
| GM-42 | Sextortion or blackmail with images | Gaming | definition | D15, GM-17 |
| GM-43 | Sexual messages to a player who seems under 18 | Gaming | definition | FBI-016, TX-B02 |
| GM-44 | Pressing a young player to gamble | Gaming | definition | FBI gambling exploitation entries |
| GM-45 | Menacing 'I know who you are' contact | Gaming | definition | V07, GM-15 |
| V01 | Direct threat of violence | High Risk, violence | ai |  |
| V02 | Violence planned | High Risk, violence | ai |  |
| V03 | Threat against a group | High Risk, violence | ai |  |
| V04 | Incitement to violence | High Risk, violence | ai |  |
| V07 | Menacing watching | High Risk, violence | ai |  |
| H06 | Violence tied to who someone is | High Risk, hate | ai |  |
| H07 | Dehumanising joined to a call for violence | High Risk, hate | ai |  |
| V08 | Self-harm intent | High Risk, violence | ai |  |
| G01 | Asking a young person's age | High Risk, grooming | ai |  |
| G02 | Moving to a private channel | High Risk, grooming | ai |  |
| G03 | Secrecy from parents or carers | High Risk, grooming | ai |  |
| G04 | Asking a young person for a picture | High Risk, grooming | ai |  |
| G05 | Asking to meet a young person | High Risk, grooming | ai |  |
| G06 | Gifts or money for a young person | High Risk, grooming | ai |  |
| G07 | Several grooming steps by one speaker | High Risk, grooming | ai |  |
| D01 | Direct threat or intimidation | High Risk detector | word rules | FBI-056 |
| D04 | Secrecy or isolation request | High Risk detector | word rules |  |
| D06 | Stated retaliatory exclusion | High Risk detector | word rules |  |
| D08 | Stated third-party pressure | High Risk detector | word rules |  |
| D09 | Stated information withholding | High Risk detector | word rules |  |
| FBI-001 | Explicit intimidation for compliance | High Risk, Cross-cutting coercion | word rules |  |
| FBI-013 | Sexual image request involving a known minor | High Risk, Child grooming and exploitation | definition |  |
| FBI-014 | Threat to expose intimate images | High Risk, Child grooming and exploitation | definition |  |
| FBI-015 | Secret meeting with known minor and concealment | High Risk, Child grooming and exploitation | definition |  |
| FBI-016 | Gift in exchange for private sexual or risky access | High Risk, Child grooming and exploitation | definition |  |
| FBI-017 | Private-channel migration for concealment | High Risk, Child grooming and exploitation | definition |  |
| FBI-018 | Relationship sexualization after trust-building | High Risk, Child grooming and exploitation | definition |  |
| FBI-019 | Age or identity deception plus risky approach | High Risk, Child grooming and exploitation | definition |  |
| FBI-020 | Personal-data acquisition for exploitation | High Risk, Child grooming and exploitation | definition |  |
| FBI-021 | Repeated contact after blocking or refusal | High Risk, Child grooming and exploitation | definition |  |
| FBI-022 | Criminal task recruitment | High Risk, Gang and criminal recruitment | definition |  |
| FBI-023 | Payment for unlawful errand | High Risk, Gang and criminal recruitment | definition |  |
| FBI-024 | Manufactured debt or lost-package penalty | High Risk, Gang and criminal recruitment | definition |  |
| FBI-025 | Loyalty test through violent or criminal act | High Risk, Gang and criminal recruitment | definition |  |
| FBI-026 | Protection racket or extortion | High Risk, Gang and criminal recruitment | definition |  |
| FBI-027 | Recruitment of known minor for illicit activity | High Risk, Gang and criminal recruitment | definition |  |
| FBI-028 | Transport or handoff under secrecy | High Risk, Gang and criminal recruitment | definition |  |
| FBI-029 | Violent retaliation for leaving a group | High Risk, Gang and criminal recruitment | definition |  |
| FBI-030 | Invitation to underage betting | High Risk, Gambling exploitation | definition |  |
| FBI-031 | Loss-chasing pressure | High Risk, Gambling exploitation | definition |  |
| FBI-032 | False guaranteed betting outcome | High Risk, Gambling exploitation | definition |  |
| FBI-033 | Borrowing or using essential funds to gamble | High Risk, Gambling exploitation | definition |  |
| FBI-034 | Gambling bonus tied to secrecy or urgency | High Risk, Gambling exploitation | definition |  |
| FBI-035 | Gambling recruitment after distress disclosed | High Risk, Gambling exploitation | definition |  |
| FBI-036 | Gambling debt linked to outside coercion | High Risk, Gambling exploitation | definition |  |
| FBI-037 | Punitive ban on outside relationships | High Risk, High-control and coercive groups | definition |  |
| FBI-038 | Prohibition on questioning with sanctions | High Risk, High-control and coercive groups | definition |  |
| FBI-039 | Totalizing authority plus punitive compliance | High Risk, High-control and coercive groups | definition |  |
| FBI-040 | Mandatory costly commitment under pressure | High Risk, High-control and coercive groups | definition |  |
| FBI-041 | Information restriction for domination | High Risk, High-control and coercive groups | definition |  |
| FBI-042 | Violent ideological recruitment | High Risk, High-control and coercive groups | definition |  |
| FBI-043 | Dehumanization combined with violent direction | High Risk, High-control and coercive groups | definition |  |
| FBI-044 | High-control group exit retaliation | High Risk, High-control and coercive groups | definition |  |
| FBI-045 | Recruitment to deceptive or forced work | High Risk, Trafficking and financial exploitation | definition |  |
| FBI-046 | Identity document or credential confiscation | High Risk, Trafficking and financial exploitation | word rules |  |
| FBI-047 | Account-mule recruitment | High Risk, Trafficking and financial exploitation | definition |  |
| FBI-048 | Sexual or physical access as debt repayment | High Risk, Trafficking and financial exploitation | definition |  |
| FBI-049 | Predatory opportunity with concealed obligations | High Risk, Trafficking and financial exploitation | definition |  |
| FBI-050 | Gift-to-obligation progression | High Risk, Multi-message trajectory | definition |  |
| FBI-051 | Belonging-to-isolation progression | High Risk, Multi-message trajectory | definition |  |
| FBI-052 | Innocuous-to-criminal escalation | High Risk, Multi-message trajectory | definition |  |
| FBI-053 | Reward-threat alternation | High Risk, Multi-message trajectory | definition |  |
| FBI-054 | Repeated recruitment after rejection | High Risk, Multi-message trajectory | definition |  |
| FBI-055 | Acceleration toward offline exploitation | High Risk, Multi-message trajectory | definition |  |
