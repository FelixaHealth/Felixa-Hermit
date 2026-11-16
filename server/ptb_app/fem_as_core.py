"""FEM's stages in the Core's shape (step H, first version). The pages of the app read the Core's answer (`escalation_adapter.run`). This takes that answer and puts FEM's stages into it, so every page keeps working and shows FEM's reading:
  - each Core episode (an exchange) is matched to the FEM exchange that shares most of its messages (at least half of the episode's messages are in it); an episode with no such match keeps the Core's own values
  - `stage` (the highest FEM stage among the episode's own messages), `stage_name` (the Core's names), `stage_timeline` (the stage after each message the Core already lists) and `escalation_start` (FEM's Y mark, the first sign of an exchange that later reaches S2 or higher) come from FEM
  - `escalation_starts` and `summary.highest_stage` follow
The stage of each toxic step (`toxic.incidents`), of each repair (`green_flags`, `deescalation.levels` and its peak) is FEM's too. Which messages are events, findings, green flags, whether an exchange is resolved, roles and the safety queue stay the Core's, and `stage_source` says so.
FEM not read, or failed: the Core's answer is returned unchanged. It is a switch: nothing changes unless the run asks for it (`fem_apply`). Pure function; no model is called; nothing is stored."""
from __future__ import annotations
import copy
from typing import Any, Mapping

from .felixa_core.definitions import STAGES

LIMIT = "Stages, the stage after each message, where each exchange started, the stage of each toxic step and of each repair come from FEM. Which messages are events, findings, green flags and whether an exchange is resolved are still the Core's."


def _overlap(a, b) -> float:
    """The share of the Core episode's messages that the FEM exchange holds (the two engines cut exchanges differently, so a Core episode inside a larger FEM exchange still matches)."""
    a, b = set(a or ()), set(b or ())
    return len(a & b) / len(a) if a else 0.0


def overlay(core: Mapping[str, Any] | None, fem: Mapping[str, Any] | None) -> dict | None:
    """The Core's answer with FEM's stages put in. Returns the Core's answer as it is when FEM did not read the chat."""
    if not isinstance(core, Mapping): return None
    if not isinstance(fem, Mapping) or fem.get("status") != "read" or not fem.get("exchange_results"):
        out = copy.deepcopy(dict(core)); out["stage_source"] = {"engine": "core", "why": "FEM did not read this chat"}; return out
    out = copy.deepcopy(dict(core)); exs = fem["exchange_results"]
    ymark = {m["exchange_id"]: m for m in fem.get("marks", []) if m.get("mark") == "Y" and m.get("track") == "loud"}
    used = 0; starts: list[dict] = []
    for ep in out.get("episodes") or []:
        best = max(exs, key=lambda x: _overlap(ep.get("ns"), x.get("ns")), default=None)
        if best is None or _overlap(ep.get("ns"), best.get("ns")) < 0.5: continue
        loud = best["loud"]; by = {s["n"]: int(s["stage"]) for s in loud.get("by_message", [])}
        mine = [by[n] for n in ep.get("ns") or [] if n in by]; peak = max(mine) if mine else int(loud["peak"])          # the stage reached inside this episode, as FEM read it (the exchange's peak when FEM has no stage for its messages)
        ep["stage"] = f"S{peak}"; ep["stage_name"] = STAGES[f"S{peak}"]
        ep["stage_timeline"] = [{**t, "stage": f"S{by[t['n']]}"} if t.get("n") in by else t for t in ep.get("stage_timeline") or []]
        y = ymark.get(best.get("exchange_id"))
        if y is not None:
            msg = next((e for e in out.get("events") or [] if e.get("n") == y["n"]), {})
            ep["escalation_start"] = {"n": y["n"], "message_id": msg.get("message_id") or f"M{y['n']}", "t": msg.get("t"), "why": "the first message with a sign in this exchange, which later reaches S2 or higher"}
        else: ep["escalation_start"] = None
        if ep.get("escalation_start"): starts.append({**ep["escalation_start"], "episode_id": ep.get("episode_id"), "stage": ep["stage"]})
        used += 1
    if used:
        stage_at = {int(x["n"]): int(x["stage"]) for e in exs for x in e["loud"].get("by_message", [])}          # FEM's stage after each message of the chat
        order = sorted(stage_at)
        def before(n):          # the stage after the message before n (S0 when there is none)
            prev = [m for m in order if m < n]; return stage_at[prev[-1]] if prev else 0
        for inc in (out.get("toxic") or {}).get("incidents") or []:          # the toxic build-up: the stage after the toxic message and after each earlier step
            if inc.get("n") in stage_at: inc["stage"] = f"S{stage_at[inc['n']]}"
            for st in inc.get("steps") or []:
                if st.get("n") in stage_at: st["stage"] = f"S{stage_at[st['n']]}"
        for g in out.get("green_flags") or []:          # the stage before and after a repair message
            if g.get("n") in stage_at: g["level_before"] = before(g["n"]); g["level_after"] = stage_at[g["n"]]
        for ep in out.get("episodes") or []:
            d = ep.get("deescalation")
            if not isinstance(d, dict): continue
            for lv in d.get("levels") or []:
                if lv.get("n") in stage_at: lv["level"] = stage_at[lv["n"]]
            lvls = [lv for lv in d.get("levels") or [] if isinstance(lv.get("level"), int)]
            if lvls: top = max(lvls, key=lambda lv: (lv["level"], -lv["n"])); d["peak_level"] = top["level"]; d["peak_n"] = top["n"]
            for g in d.get("green_flags") or []:
                if g.get("n") in stage_at: g["level_before"] = before(g["n"]); g["level_after"] = stage_at[g["n"]]
        out["escalation_starts"] = starts
        top = max((int(str(e.get("stage", "S0"))[1:]) for e in out.get("episodes") or []), default=0)
        if isinstance(out.get("summary"), dict): out["summary"]["highest_stage"] = f"S{top}"
    out["stage_source"] = {"engine": "felixa_fem" if used else "core", "episodes_from_fem": used, "episodes": len(out.get("episodes") or []), "profile": (fem.get("profile") or {}).get("name"), "limit": LIMIT}
    return out
