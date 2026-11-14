"""A pretend model for the whole AI phase of a run (the reading, the second look, the pattern pass and the big-picture rewrite). Synthetic text only, no network, no real model.

It records every call (which pass, when it started and ended, how many were running at once), can answer each pass with a prepared answer, and can fail each pass in a chosen way (raise an error, answer with
prose, answer with the wrong shape ...). The recorded answers in `RECORDED` are what a real model (Haiku, through the `claude` command) wrote for synthetic chats, cut down to a few lines: the shapes are real."""
import asyncio, json, re, threading, time

LINE = re.compile(r"^>>(\d+)\. [A-Z]: (.*)$", re.M)
MARKED = re.compile(r"^\*\[(\d+)\]", re.M)                  # the messages a check is about are marked with a star in its prompt


def cited(answer, user: str):
    """A model that follows the prompt names the messages it relies on: a "weaker" or "not_confirmed" answer that names none gets the first two marked messages of the chat it was shown. (verify.validate does not use
    such an answer without a message that was shown to the check; a test of that gives PretendModel cite=False.)"""
    if isinstance(answer, dict) and answer.get("verdict") in ("weaker", "not_confirmed") and not answer.get("messages"):
        return {**answer, "messages": [int(n) for n in MARKED.findall(user)][:2]}
    return answer


def kind_of(system: str) -> str:
    if "tag MESSAGES by their wording, for online empathy" in system: return "empathy"
    if "You check ONE claim" in system: return "check"
    if "mark MESSAGES whose wording shows one of the tracks" in system: return "tracks"
    if "name PATTERNS" in system: return "patterns"
    if "soft signals" in system: return "hints"
    if "rewrite a short summary" in system: return "polish"
    return "reading"


class PretendModel:
    last_error = None

    def __init__(self, patterns=None, hints=None, polish=None, fail=None, delay=0.0, gate=None, jitter=False, checks=None, cite=True, tracks=None, empathy=None):
        """patterns/hints/polish/checks/tracks: the answer (a dict, a JSON string, or a function of the user text); `checks` answers the check of a finding and says "holds" when it is left out; `tracks` answers one window of the
        Tracks pass and says "read to the end, no mark" when it is left out; `empathy` answers one window of the Empathy pass and says "read to the end, no tag" (one empty entry per message) when it is left out. `cite`: a check answer (a dict)
        of "weaker" or "not_confirmed" with no message gets the marked messages of the prompt, as a model that follows the prompt would give them (see `cited`); False gives the answer as it is.
        fail: {kind: exception to raise | text to answer with}. delay: seconds each call takes.
        gate: a threading.Event; every call waits for it (to look at a run while it is still going). jitter: the calls take 1, 1.5 or 2 times `delay` in turn, so they do not all end together."""
        self.jitter = jitter; self.answers = {"patterns": patterns, "hints": hints, "polish": polish, "check": checks, "tracks": tracks, "empathy": empathy}; self.fail = fail or {}; self.delay = delay; self.gate = gate; self.cite = cite
        self.lock = threading.Lock(); self.cur = 0; self.peak = 0; self.calls = 0; self.events: list[tuple[str, str, float]] = []; self.users: dict[str, list[str]] = {"reading": [], "hints": [], "patterns": [], "polish": [], "check": [], "tracks": [], "empathy": []}
        self.systems: dict[str, str] = {}; self.t0 = time.monotonic()

    def kinds(self, what: str = "start") -> list[str]:
        return [k for k, w, _t in self.events if w == what]

    async def __call__(self, system, user, model, schema):
        kind = kind_of(system)
        with self.lock:
            self.calls += 1; self.cur += 1; self.peak = max(self.peak, self.cur); self.events.append((kind, "start", time.monotonic() - self.t0)); self.users[kind].append(user); self.systems[kind] = system
        try:
            if self.gate is not None:
                while not self.gate.is_set(): await asyncio.sleep(0.005)
            await asyncio.sleep(self.delay * ((1 + 0.5 * (self.calls % 3)) if self.jitter else 1))
            f = self.fail.get(kind)
            if isinstance(f, BaseException): raise f
            if isinstance(f, str): return f, {"done_reason": "stop"}
            if kind == "reading":
                nums = [int(n) for n, _ in LINE.findall(user)]
                return json.dumps({"seen": max(nums, default=0), "r": []}), {"done_reason": "stop"}
            ans = self.answers[kind]; ans = ans(user) if callable(ans) else ans
            if ans is None and kind == "tracks": ans = {"seen": int(re.search(r"Read the messages from \[\d+\] to \[(\d+)\]", user).group(1)), "marks": []}
            if ans is None and kind == "empathy":
                lo, hi = map(int, re.search(r"Read the messages from \[(\d+)\] to \[(\d+)\]", user).groups()); ans = {"seen": hi, "r": [{"n": int(n), "t": []} for n, _w, _t in re.findall(r"^\[(\d+)\] (P\d+): (.*)$", user, re.M) if lo <= int(n) <= hi]}
            if ans is None: ans = {"patterns": []} if kind == "patterns" else ({"observations": []} if kind == "hints" else ({"verdict": "holds", "reason": "no_plain_explanation", "messages": []} if kind == "check" else {}))
            if kind == "check" and self.cite: ans = cited(ans, user)
            return (ans if isinstance(ans, str) else json.dumps(ans)), {"done_reason": "stop"}
        finally:
            with self.lock:
                self.cur -= 1; self.events.append((kind, "end", time.monotonic() - self.t0))


# What a real model wrote for synthetic chats (Dana and Theo, invented), cut down. The step numbers fit the LOOP chat of test_patterns_ai.
RECORDED = {
    "fenced_with_prose": "Here are the patterns I found:\n```json\n" + json.dumps({"patterns": [{"key": "pressure_loop", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}], "strength": 3, "counter_evidence": [6]}]}) + "\n```\nLet me know if you need more.",
    "trailing_comma": '{"patterns": [{"key": "pressure_loop", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"},], "strength": 2,}]}',
    "prose_only": "I looked at the messages and I can see that one person keeps asking and the other keeps saying no. There is no JSON for that, sorry.",
    "empty": "",
    "reading_shape": '{"seen": 9, "r": [{"n": 2, "c": [{"id": "pp.warm", "k": 2, "p": 3}]}]}',
    "unknown_key": json.dumps({"patterns": [{"key": "owner_is_toxic", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}], "strength": 3}]}),
    "borrowed_step_names": json.dumps({"patterns": [{"key": "guilt_cycle", "steps": [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reply"}, {"n": 5, "step": "guilt"}], "strength": 2}]}),
    "unsorted": json.dumps({"patterns": [{"key": "pressure_loop", "steps": [{"n": 3, "step": "reask"}, {"n": 1, "step": "ask"}, {"n": 4, "step": "decline"}, {"n": 2, "step": "decline"}], "strength": 2}]}),
    "nothing": '{"patterns": []}', "null": "null",
}
