"""The marks task: read one chat and answer with its five marks. Training, evaluation and the Teach queue all use these exact words.

Answer format (positions count from 1, null when a mark is missing):
  {"T": 3, "I": 5, "E": 7, "B": null, "toxic": [7], "high_risk": [], "de_escalation": []}   (and "I_more", "E_more" when I or E is marked on more messages)
T, I and E come once each, in that order, each on a later message than the one before.
Optional "T_react" (T-prime, docs/MARKS_DEFINITIONS_v2_DRAFT.md): [{"n": 5, "kind": "irritated"}], a tense reaction after T, one kind per message, strictly after T.
Inside the code the marks are 0-based and T_react is [{"n": <0-based>, "kind": ...}]; to_answer and parse_answer convert exactly like I_more and E_more."""
import json, re

T_REACT_KINDS = ("upset", "irritated", "sarcasm", "dismissive", "self_centred", "confused")      # the six tense signals, docs/TENSION_SIGNALS.md

SYSTEM = """You read a chat between people and mark where it turns hostile. Answer with one JSON object and nothing else.
T: the first sign the mood is cooling (a short, flat or sarcastic reply, nobody attacked yet).
I: the first message that attacks or belittles a person. The tone clearly turns.
E: the message where two people hit back and forth and the chat becomes a fight.
B: the first message where the exchange has broken down: open abuse or hate, one side leaves or goes silent, the chat can no longer work.
toxic: every message with trash talk or verbal abuse aimed at a person or group: insults, name-calling, slurs, mocking, shaming, wishing someone ill. It hurts feelings and puts no body in danger.
de_escalation: every message where someone tries to calm the situation: apologises, backs down, asks to stop fighting, suggests a break or a fair way forward, or answers hostility with kindness.
high_risk: every message that puts a person in danger: a threat or plan to hurt someone, a weapon, urging others to harm someone, intent to self-harm, or grooming and sexual exploitation of a child (asking a child's age, moving to a private app, keeping secrets from parents, asking for pictures or to meet). Insults are toxic, not high_risk. Blackmail is high_risk only when it threatens physical harm or involves a child; otherwise it is toxic. A message can be both.
Positions are message numbers, counted from 1. T comes before I, I before E, and E before B. Use null for a mark that does not occur. T and B are marked once. While the chat goes back and forth before a full fight, I and E may be marked on more messages: add the later ones as "I_more" or "E_more": [positions] (each after its first). A message may carry I and E together, but never T with I or E. Leave I_more and E_more out when there is none.
Banter between friends is normal talk. Example: {"T": 3, "I": 5, "E": 7, "B": null, "toxic": [7], "high_risk": [], "de_escalation": []}"""

# The second prompt: the same text plus the new T wording and a T-prime paragraph. SYSTEM above stays byte for byte as it is (tests pin its hash).
# Use it only through system_prompt(tprime=True); the default is the old one.
SYSTEM_V2 = SYSTEM.replace(
    "T: the first sign the mood is cooling (a short, flat or sarcastic reply, nobody attacked yet).",
    "T: tension, the first action and reaction. Mark the action: the first message that cools the mood or sets the next person off, with nobody attacked yet. The action shows less effort, less warmth, more distance, withheld engagement, a flat or negative verdict, a limit or a no after a warm stretch, a late reply, or a tense tone; or a reply by a different person within 3 messages shows a tense reaction. A visible sign is required. Intent does not matter.") + """
T_react: a message after T that shows a tense signal, with its kind: upset (worry, hurt, over-apologising), irritated (short sharp replies, capitals, "whatever"), sarcasm (a veiled dig, "sure, if you say so"), dismissive (off-topic, ignores the question, shrugs it off), self_centred (turns it to oneself), confused ("what do you mean?", "are you mad?"). Add "T_react": [{"n": position, "kind": kind}]. Each T_react is strictly after T and has one kind. It can share a message with I, E or de_escalation, never with T. Without a T there is no T_react. It repeats while the tension continues. Leave it out when there is none."""
assert SYSTEM_V2 != SYSTEM
PROMPT_OLD, PROMPT_V2 = "v1", "v2"


def system_prompt(tprime: bool = False) -> str:
    """The one switch between the two prompts. Default False: the old SYSTEM, so every old run and test is unchanged."""
    return SYSTEM_V2 if tprime else SYSTEM


def with_definitions(prompt: str, definitions: dict | None) -> str:
    """The prompt with the owner's definitions of the marks added. Without any, the prompt is unchanged."""
    lines = "".join(f"\n{k}: {definitions[k]}" for k in ("T", "I", "E", "B", "de_escalation") if (definitions or {}).get(k))
    return prompt + "\nThe definitions the raters used. Where they differ from the lines above, these count:" + lines if lines else prompt


def format_chat(messages: list[dict]) -> str:
    return "\n".join(f'{i + 1}. {m.get("who", "?")}: {m.get("text", "")}' for i, m in enumerate(messages))


def to_answer(marks: dict) -> str:
    """marks: {T, I, E (0-based or missing), tox [...], hr [...]} -> the answer text the model must write."""
    one = lambda v: None if v is None else v + 1
    out = {"T": one(marks.get("T")), "I": one(marks.get("I")), "E": one(marks.get("E")), "B": one(marks.get("B")),
           "toxic": [x + 1 for x in sorted(marks.get("tox") or [])], "high_risk": [x + 1 for x in sorted(marks.get("hr") or [])],
           "de_escalation": [x + 1 for x in sorted(marks.get("de") or [])]}
    for k in ("T", "I", "E", "B"):
        if marks.get(k + "_more"):
            out[k + "_more"] = [x + 1 for x in sorted(marks[k + "_more"])]      # the mark again, while the chat goes back and forth
    react = clean_react(marks.get("T_react"))
    if react:
        out["T_react"] = [{"n": r["n"] + 1, "kind": r["kind"]} for r in react]      # 1-based in the answer, 0-based in the marks
    return json.dumps(out)


def clean_react(v) -> list:
    """T_react as the marks hold it ([{"n": 0-based, "kind"}]): well-formed entries only, sorted by message, no repeats. No order check here (see in_order)."""
    out = {}
    for r in v or []:
        if isinstance(r, dict) and isinstance(r.get("n"), int) and not isinstance(r.get("n"), bool) and r.get("kind") in T_REACT_KINDS:
            out.setdefault(r["n"], r["kind"])
    return [{"n": n, "kind": out[n]} for n in sorted(out)]


def parse_answer(text: str, n: int) -> dict | None:
    """The model's text -> marks (0-based), or None when it is not an answer in the format."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    out: dict = {}
    for k in ("T", "I", "E", "B"):
        v = d.get(k)
        if v is None:
            continue
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= n:
            return None
        out[k] = v - 1
    for k in ("T", "I", "E", "B"):
        more = d.get(k + "_more") or []
        if more:
            if not isinstance(more, list) or any((not isinstance(x, int)) or isinstance(x, bool) or not 1 <= x <= n for x in more):
                return None
            out[k + "_more"] = sorted(set(x - 1 for x in more))
    react = d.get("T_react")
    if react:
        if not isinstance(react, list):
            return None
        seen: dict = {}
        for r in react:
            ok = isinstance(r, dict) and isinstance(r.get("n"), int) and not isinstance(r.get("n"), bool) and 1 <= r["n"] <= n and r.get("kind") in T_REACT_KINDS
            if not ok or seen.setdefault(r["n"] - 1, r["kind"]) != r["kind"]:      # a bad entry, an unknown kind, or two kinds on one message
                return None
        out["T_react"] = [{"n": i, "kind": seen[i]} for i in sorted(seen)]
    for src, dst in (("toxic", "tox"), ("high_risk", "hr"), ("de_escalation", "de")):
        v = d.get(src) or []
        if not isinstance(v, list) or any((not isinstance(x, int)) or isinstance(x, bool) or not 1 <= x <= n for x in v):
            return None
        out[dst] = sorted(set(x - 1 for x in v))
    return out


def in_order(m: dict) -> bool:
    """The first T, I, E and B in that order; only I and E may share a message."""
    react = m.get("T_react")
    if react and (m.get("T") is None or any(r["n"] <= m["T"] for r in react)):         # T-prime needs a T and comes strictly after it; free against I, E, B and D
        return False
    present = [(k, m[k]) for k in ("T", "I", "E", "B") if m.get(k) is not None]
    return all(not (v2 < v1 or (v2 == v1 and not (k1 == "I" and k2 == "E"))) for (k1, v1), (k2, v2) in zip(present, present[1:]))
