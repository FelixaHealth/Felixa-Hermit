"""The second look of the Hermit AI reader: which messages the hints and the AI pattern pass are given, and what that costs.

Why this module exists. The old AI reading chose the messages itself (`pipeline.Reading.chosen`) and `ai_run.run_ai` built the windows of the hints and of the pattern pass from them. The Hermit reader reads every message
for its own layers and never fills `Reading.chosen`: `pipeline.run_hermit` made an empty Reading and never called `run_ai`, so the hints and the AI pattern pass did not run at all (summary.hints.ran and
summary.patterns.ai.ran were False, with 0 windows, on every Hermit run). Here the chosen messages come from what the Hermit reader marked:
  - a Toxic match, a coercion or hate act (a fact that passed felixa_safety's proof)            weight 3
  - an escalation candidate (ESC-xx or a stop request)                                           weight 2
  - a cue of the 90 behaviour cues other than the constructive `cnt.*` ones                       weight 1
  - a message inside the span of a pattern the word rules found                                   weight 1
Each marked message is shown with a little context (CONTEXT_BEFORE_MARK before it, CONTEXT_AFTER_MARK after it). Windows are built by hints.make_windows with the same character budget as the old route. Cost cap: at most
config.HERMIT_LOOK_MAX_WINDOWS windows; when there are more, the windows with the most weight are kept (a tie keeps the earlier one), so the same chat always gives the same windows. A calm chat marks nothing and the pass does not run.
What the AI says is validated by the same rules as before (hints.validate, patterns_ai.validate: a closed key list, the steps must be real messages); the checks of the patterns it named are verify.py's. Pure code, no model call here.
Nothing here reads, keeps or logs the text of a message: only numbers."""
from __future__ import annotations
from typing import Any, Mapping, Sequence

from . import config, estimate, hints as hints_mod

CONTEXT_BEFORE_MARK = 3              # messages shown before a marked one (the question or the ask it answers)
CONTEXT_AFTER_MARK = 1               # and after it (the reply)
W_FACT, W_ESCALATION, W_CUE, W_RULE = 3, 2, 1, 1
CONSTRUCTIVE = "cnt."                # the cues of accountable, clarifying, affirming, thanking and shared-laughter behaviour are not tension


def weights(res: Any, prepared: Sequence[Mapping], rule_instances: Sequence[Mapping] = ()) -> dict[int, int]:
    """{index in `prepared`: weight} of the messages the Hermit reader marked. `res` is a hermit_reader.HermitRead; `rule_instances` the patterns the word rules found (their `span` is message numbers).
    A hand-off, contact-only, pasted or sung-list message is never marked (the pattern pass does not read them)."""
    pos = {int(m["i"]): k for k, m in enumerate(prepared)}; out: dict[int, int] = {}

    def mark(n: Any, w: int) -> None:
        k = pos.get(n) if isinstance(n, int) and not isinstance(n, bool) else None
        if k is None: return
        m = prepared[k]
        if m.get("hand") or m.get("contact") or m.get("pasted") or m.get("block"): return
        out[k] = out.get(k, 0) + w
    for f in (*getattr(res, "coercion_facts", ()), *getattr(res, "hate_facts", ())): mark(f.get("n"), W_FACT)
    for c in getattr(res, "toxic", ()): mark(c.get("n"), W_FACT)
    for c in getattr(res, "escalation", ()): mark(c.get("n"), W_ESCALATION)
    for n, hits in getattr(res, "cues", {}).items():
        if any(not str(getattr(h, "cue", "")).startswith(CONSTRUCTIVE) for h in hits): mark(n, W_CUE)
    for inst in rule_instances:
        span = inst.get("span") or (0, 0); a, b = int(span[0]), int(span[1])
        if a <= 0 or b < a: continue
        for k, m in enumerate(prepared):
            if a <= int(m["i"]) <= b: mark(int(m["i"]), W_RULE)
    return out


def chosen_of(weight: Mapping[int, int], prepared: Sequence[Mapping]) -> list[int]:
    """The marked messages with a little context, as indexes in order: each marked one, CONTEXT_BEFORE_MARK before it and CONTEXT_AFTER_MARK after it (never a hand-off message)."""
    keep: set[int] = set()
    for k in weight:
        for j in range(max(0, k - CONTEXT_BEFORE_MARK), min(len(prepared), k + CONTEXT_AFTER_MARK + 1)):
            if not prepared[j].get("hand"): keep.add(j)
    return sorted(keep)


def windows_of(weight: Mapping[int, int], prepared: Sequence[Mapping], engine_key: str, max_windows: int | None = None) -> tuple[list[list[int]], dict]:
    """(windows, plan). The windows are lists of indexes into `prepared`, in chat order, at most `max_windows` (config.HERMIT_LOOK_MAX_WINDOWS). `plan`: marked (messages the reader marked), chosen (marked plus context),
    windows_all (windows before the cap), windows (kept), left_out (windows dropped by the cap), shown (messages in the kept windows), chars (characters of chat in them): numbers only."""
    cap = config.HERMIT_LOOK_MAX_WINDOWS if max_windows is None else max_windows
    chosen = chosen_of(weight, prepared)
    if not chosen: return [], {"marked": 0, "chosen": 0, "windows_all": 0, "windows": 0, "left_out": 0, "shown": 0, "chars": 0}
    budget = config.SECOND_LOOK_CHARS.get(engine_key, 14000)
    wins = hints_mod.make_windows(chosen, prepared=prepared, budget=budget, contiguous=False)
    total = len(wins)
    if len(wins) > cap:
        rank = sorted(range(len(wins)), key=lambda i: (-sum(weight.get(k, 0) for k in wins[i]), i))[:cap]                  # most weight first; a tie keeps the earlier window
        wins = [wins[i] for i in sorted(rank)]
    chars = sum(10 + len(hints_mod.shown_line(prepared[k])) for w in wins for k in w)
    return wins, {"marked": len(weight), "chosen": len(chosen), "windows_all": total, "windows": len(wins), "left_out": total - len(wins), "shown": sum(len(w) for w in wins), "chars": chars}


def estimate_of(plan: Mapping, engine_key: str, model: str | None, checks: int = 0) -> dict:
    """What the pass is expected to cost and take, from the plan: calls (two for each window, the hints and the patterns, plus `checks` check calls), seconds (estimate.look_seconds) and price (estimate.look_cost)."""
    windows = int(plan.get("windows") or 0); calls = 2 * windows + int(checks)
    return {"calls": calls, "seconds": int(round(estimate.look_seconds(int(plan.get("shown") or 0), checks, engine_key, model))), "cost": estimate.look_cost(int(plan.get("chars") or 0), windows, checks, engine_key, model)}
