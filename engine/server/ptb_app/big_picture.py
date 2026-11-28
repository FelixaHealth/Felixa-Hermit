"""The big picture: a short, plain description of what the MESSAGES are doing, built from the pattern instances.

It is built from templates, always. An AI may polish the headline and the paragraph (patterns_ai.polish), and the server checks that again (same filters as hints). It never says what a person thinks, wants or
means, and never labels a person. It uses first names when they are clear, otherwise "one person".

Shape: {headline: str, paragraph: str, dynamics: [{label, detail}] (at most 4), other_explanations: [str] (2 or 3), what_to_check: [str] (2 or 3), source: "template" | "ai"}"""
from __future__ import annotations
import re
from collections import Counter
from typing import Mapping, Sequence

from . import patterns

MAX_DYNAMICS = 4

HEADLINES = {
    "pressure_loop": "{asking} keeps asking while {answering} keeps setting limits",
    "asking_after_stepback": "{asking} keeps asking after {answering} said clearly that they were stepping back",
    "guilt_cycle": "After {answering} says no, {asking} shows hurt and then asks again",
    "push_pull": "{mover} moves close, then away, again and again",
    "pursue_withdraw": "{pursuer} keeps reaching out while {withdrawer} holds back",
    "love_bombing": "{sender} sends a burst of very warm words",
    "intermittent_reward": "Warm replies from {replier} come and go while {waiting} keeps reaching out",
    "future_faking": "{promiser} makes plans and promises that do not happen",
    "moving_goalposts": "A request from {asking} grows each time {answering} meets it",
    "side_channel": "{speaker} asks to keep things quiet or private",
    "insinuation": "{speaker} hints that other people cannot be trusted",
    "boundary_testing": "{asking} asks for small steps next to a limit that {answering} set",
    "hot_cold": "{sender} sends warm and cool messages, one after the other",
    "deflect_clarity": "{asking} asks for a clear answer and the replies move to other topics",
    "bargaining": "{asking} offers something in return after {answering} says no",
    "charm_then_ask": "{speaker} sends warm words right before asking for something",
    "blame_shifting": "When {raising} raises a worry, the reply turns it back",
    "silence_pressure": "After {raising} asks, the replies from {silent} go cold or quiet",
    "isolation_nudging": "{speaker} makes remarks about other people in the life of {listener}",
    "reframe_no": "After a no from {answering}, {asking} treats it as a test",
    "apology_repeat": "{speaker} says something personal, says sorry, and then says it again",
    "probing": "{asker} keeps coming back to money or who owns what",
    "tit_for_tat": "{starting} and {answering} trade messages that get sharper each round",
    "criticism_cascade": "{criticising} sends messages that criticise {answering}, and the replies end in mockery",
    "failed_repair": "A call for calm from {calming} is brushed off by {answering}, and the fight goes on",
    "pile_on": "Several members add to the criticism of {target}",
    "scapegoating": "After a loss, blame settles on {target} and others repeat it",
    "ignored_in_group": "Posts from {speaking} go without an answer while the group talks on",
    "help_unanswered": "A request for help from {asking} gets no answer from the group",
    "dissent_shut_down": "A doubt from {doubting} is dismissed, and the plan goes on without it",
    "mood_spread": "A negative tone that starts with {first} is taken up by other members",
    "us_vs_them": "{speaker} and other members label an outside group, and a member who disagrees gets sharp replies",
    "ultimatum_ladder": "{demanding} makes a demand, and a threat after {answering} says no",
    "tilt_spiral": "In the game chat, a mistake leads to blame, blame back and an exit",
    "insult_after_missed_promise": "{insulting} answers a late promise from {promising} with insults",
    "contempt_after_question": "{rejecting} answers a question from {questioning} with contempt and rejection",
    "conditional_threat": "{demanding} follows a demand with an if-then message after {answering} sets a limit",
    "pressure_to_hostility": "{pressing} asks again after a no from {refusing}, and the wording turns rude",
    "debt_then_attack": "{holding_debt} holds up past help as a debt, then turns on the character of {pushing_back}",
}
LINE = {                                      # one plain sentence about the strongest pattern. Placeholders: roles, {r} repeats, {a} {b} first and last message
    "pressure_loop": "{asking} asked again {r} {times} after {answering} said no or not now, between messages {a} and {b}.",
    "asking_after_stepback": "{asking} asked {r} {times} after {answering} said clearly that they were stepping back, between messages {a} and {b}.",
    "guilt_cycle": "After a no, {asking} showed hurt or loss and then asked again, {r} {times}, between messages {a} and {b}.",
    "push_pull": "{mover} went from warm words to distance and back, {r} {times}, between messages {a} and {b}.",
    "pursue_withdraw": "{pursuer} reached out and {withdrawer} held back, {r} {times}, between messages {a} and {b}.",
    "love_bombing": "{sender} sent {r} very warm messages close together, between messages {a} and {b}.",
    "intermittent_reward": "Warm and cool replies from {replier} alternated while {waiting} kept reaching out, between messages {a} and {b}.",
    "future_faking": "{promiser} made plans or promises that were not followed through, {r} {times}, between messages {a} and {b}.",
    "moving_goalposts": "A request from {asking} grew after it was met, {r} {times}, between messages {a} and {b}.",
    "side_channel": "{speaker} asked to keep something quiet or private, {r} {times}, between messages {a} and {b}.",
    "insinuation": "{speaker} hinted that someone else cannot be trusted, with no source named, {r} {times}, between messages {a} and {b}.",
    "boundary_testing": "{asking} asked for smaller or different steps next to a limit, {r} {times}, between messages {a} and {b}.",
    "hot_cold": "{sender} sent warm words and cool or clear-no words one after the other, {r} {times}, between messages {a} and {b}.",
    "deflect_clarity": "{asking} asked for a clear answer and the reply moved to another topic, {r} {times}, between messages {a} and {b}.",
    "bargaining": "{asking} offered something in return after a no, {r} {times}, between messages {a} and {b}.",
    "charm_then_ask": "{speaker} sent warm words or praise and then asked for something, {r} {times}, between messages {a} and {b}.",
    "blame_shifting": "A worry from {raising} was met with blame, {r} {times}, between messages {a} and {b}.",
    "silence_pressure": "A cold reply or a long quiet followed a request from {raising}, {r} {times}, between messages {a} and {b}.",
    "isolation_nudging": "{speaker} made remarks about other people in the life of {listener}, {r} {times}, between messages {a} and {b}.",
    "reframe_no": "{asking} treated a no as a test, {r} {times}, between messages {a} and {b}.",
    "apology_repeat": "{speaker} said something physical or very personal, then sorry, then something like it again, {r} {times}, between messages {a} and {b}.",
    "probing": "{asker} asked about money, a payment or who owns what, {r} {times}, between messages {a} and {b}.",
    "tit_for_tat": "{starting} and {answering} took turns with sharp messages, {r} {times} after the first two, between messages {a} and {b}.",
    "criticism_cascade": "{criticising} sent messages that criticise {answering} as a person, the reply defended, and mockery followed, between messages {a} and {b}.",
    "failed_repair": "After {calming} asked to calm things down, {answering} brushed it off and the fight went on, between messages {a} and {b}.",
    "pile_on": "Sharp messages about {target} came from several members, {r} {times} after the first, between messages {a} and {b}.",
    "scapegoating": "After a loss or a mistake, blame was put on {target} and repeated by others, between messages {a} and {b}.",
    "ignored_in_group": "Posts from {speaking} were not answered, {r} {times}, while others went on talking, between messages {a} and {b}.",
    "help_unanswered": "A request for help from {asking} was not answered by the group, between messages {a} and {b}.",
    "dissent_shut_down": "A doubt from {doubting} was dismissed or mocked and the plan went ahead, between messages {a} and {b}.",
    "mood_spread": "A negative tone from {first} was matched by other members, {r} {times}, between messages {a} and {b}.",
    "us_vs_them": "An outside group was labelled in messages from more than one member, and a member who disagreed got sharp replies, between messages {a} and {b}.",
    "ultimatum_ladder": "{demanding} made a demand, then a threat after a no, between messages {a} and {b}.",
    "tilt_spiral": "A mistake in the game was called out, blame went back and forth, and someone muted or left, between messages {a} and {b}.",
    "insult_after_missed_promise": "{promising} made a promise that was late, and {insulting} answered with insults aimed at the person, between messages {a} and {b}.",
    "contempt_after_question": "{questioning} asked a plain question, and {rejecting} answered with a complaint and then insults, between messages {a} and {b}.",
    "conditional_threat": "{demanding} made a demand, {answering} set a limit, and an if-then message with a bad consequence followed, between messages {a} and {b}.",
    "pressure_to_hostility": "{pressing} asked again after a no from {refusing}, with rude or dismissive wording, between messages {a} and {b}.",
    "debt_then_attack": "{holding_debt} pointed at past help as a debt, and after a pushback turned to the character of {pushing_back}, between messages {a} and {b}.",
}
GENERIC_EXPLANATIONS = ["The file may be missing parts of the story, such as calls or meetings.", "The messages may sound different to the people in them than they do on the page."]
GENERIC_CHECKS = ["What would be clear and fair for both sides?", "Do the messages match what really happened?"]
NOT_PROVEN = "This describes the messages only, it does not say what anyone thinks or wants, and nothing here is proven."


def first_names(participants: Sequence[str]) -> dict[str, str]:
    """A short name for each speaker: the first word when it is not shared, else the full name. A tag in square brackets ("[Work] Ben") is not a part of the name: the page says "Ben" (as the chat does,
    chat_names), unless another speaker would then have the same name."""
    bare = {p: " ".join(re.sub(r"\[[^\]]*\]", " ", p).split()) or p for p in participants}
    out = {}
    for p in participants:
        w = bare[p].split()
        f = w[0] if w else bare[p]
        out[p] = f if len(w) > 1 and sum(1 for q in participants if bare[q].split()[:1] == [f]) == 1 else bare[p]
    same = Counter(out.values())
    return {p: (v if same[v] == 1 else p) for p, v in out.items()}


def _fmt(tpl: str, roles: Mapping[str, str], short: Mapping[str, str], **kw) -> str:
    names = {k: short.get(v, v) for k, v in roles.items()}
    return tpl.format(**{**names, **kw})


def _times(n: int) -> str:
    return "time" if n == 1 else "times"


OTHER_LANGUAGE = "Felixa's word rules read English wording. This chat looks like it is in another language, so little can be found here."          # no claim about what an AI engine can read: that was not tested


def build(plist: Sequence[Mapping], participants: Sequence[str], messages_read: int, more_above: bool | None = None, one_speaker: str = "", other_language: bool = False) -> dict:
    """`plist` is RESULT.patterns (already filtered and sorted by strength). Always returns the full shape. `more_above` says whether something shows only at a higher level of the meter (False: the empty text
    does not send the person up the meter, because there is nothing more up there; None: not known, it says so as before). `one_speaker` is one plain sentence for a chat whose messages come from one person
    (patterns between people could not be checked): the empty text puts it first and says it in the headline. `other_language` says the chat looks like it is not in English and only the word rules read it: the
    empty text then gives that as the reason, not "short chats give little to read"."""
    short = first_names(participants)
    if not plist:
        reason = OTHER_LANGUAGE if other_language else ("" if one_speaker else "The word rules read only direct wording, and short chats give little to read.")
        opening = (one_speaker + " That is not the same as finding nothing. This does not mean all is well." if one_speaker           # the check could not be done: "not detected" would say it was done
                   else f"Not detected: we looked at {messages_read:,} {'message' if messages_read == 1 else 'messages'} and found no pattern{' at this level' if more_above else ''}. This does not mean all is well.")
        return {"headline": "Patterns between people could not be checked" if one_speaker else "No clear pattern in how these messages answer each other",
                "paragraph": opening + (" " + reason if reason else "") + ("" if more_above is False else " Move the meter up to see weaker signs."),
                "dynamics": [], "other_explanations": list(GENERIC_EXPLANATIONS), "what_to_check": list(GENERIC_CHECKS), "source": "template"}
    top = plist[0]; lib = patterns.BY_KEY[top["key"]]
    head = _fmt(HEADLINES[top["key"]], top["roles"], short)
    both_mixed = len({p["roles"].get("sender") or p["roles"].get("mover") for p in plist if p["key"] in ("hot_cold", "push_pull")} - {None}) >= 2          # warm words next to distance or a clear limit, from each side
    sure = {c: sum(1 for p in plist if p.get("confidence") == c) for c in ("clear", "likely", "possible")}
    split = ", ".join(f"{n} {w}" for n, w in ((sure["clear"], "clear"), (sure["likely"], "likely"), (sure["possible"], "weak sign" if sure["possible"] == 1 else "weak signs")) if n)
    sents = [f"We looked at {messages_read:,} {'message' if messages_read == 1 else 'messages'} and found {len(plist)} {'pattern' if len(plist) == 1 else 'patterns'} in how they answer each other"
             + (f" ({split})." if len(plist) > 1 else ".")]
    r = max(1, int(top.get("repeats") or 1)); a, b = top["span"]["from_n"], top["span"]["to_n"]
    sents.append(_fmt(LINE[top["key"]], top["roles"], short, r=r, times=_times(r), a=a, b=b))
    fn = lib["function"] if lib["function"].endswith(".") else lib["function"] + "."
    sents.append("What this does in the exchange: " + fn[0].lower() + fn[1:])
    ce = next(iter(top.get("counter_evidence") or []), None)
    if both_mixed: sents.append("Both sides send mixed signals at times: warm words and clear limits sit side by side.")
    elif ce: sents.append(f"Some messages point the other way, such as message {ce['n']}, so the picture is mixed.")
    sents = sents[:4] + ([one_speaker] if one_speaker else []) + [NOT_PROVEN]
    dyn = []; seen = set()
    for p in plist:
        if p["key"] in seen: continue
        seen.add(p["key"]); lb = patterns.BY_KEY[p["key"]]
        who = _fmt(LINE[p["key"]], p["roles"], short, r=max(1, int(p.get("repeats") or 1)), times=_times(max(1, int(p.get("repeats") or 1))), a=p["span"]["from_n"], b=p["span"]["to_n"])
        dyn.append({"label": lb["name"], "detail": who})
        if len(dyn) >= MAX_DYNAMICS: break
    expl = list(lib["alternatives"][:2]); chk = list(lib["what_to_check"][:2])
    for p in plist[1:3]:
        lb = patterns.BY_KEY[p["key"]]
        if len(expl) < 3 and lb["alternatives"][0] not in expl: expl.append(lb["alternatives"][0])
        if len(chk) < 3 and lb["what_to_check"][0] not in chk: chk.append(lb["what_to_check"][0])
    while len(expl) < 2: expl.append(GENERIC_EXPLANATIONS[len(expl) - 1])
    while len(chk) < 2: chk.append(GENERIC_CHECKS[len(chk) - 1])
    return {"headline": head, "paragraph": " ".join(sents), "dynamics": dyn, "other_explanations": expl[:3], "what_to_check": chk[:3], "source": "template"}
