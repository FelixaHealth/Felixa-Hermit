"""Mood (mood_ai): each message positive, negative or neither. A fake caller only: no network, no model, made-up text."""
import asyncio, json, re

from ptb_app import mood_ai
from test_hermit_reader import prep


class Mood:
    """Odd numbers positive, numbers divisible by 4 negative, the rest neither. `bad` windows get a reply that cannot be read."""
    def __init__(self, bad=()): self.calls = 0; self.bad = set(bad); self.users = []

    async def __call__(self, system, user, model, schema):
        self.calls += 1; self.users.append(user)
        if self.calls in self.bad: return "not json at all", {"done_reason": "stop"}
        nums = [int(x) for x in re.findall(r"^\[(\d+)\]", user, re.M)]; lo, hi = [int(x) for x in re.search(r"from \[(\d+)\] to \[(\d+)\]", user).groups()]
        r = [{"n": n, "t": ([{"k": "positive", "c": 3}] if n % 2 else [{"k": "negative", "c": 3}] if n % 4 == 0 else [])} for n in nums if lo <= n <= hi]
        return json.dumps({"seen": hi, "r": r}), {"done_reason": "stop"}


def test_each_message_is_positive_negative_or_neither():
    p = prep([f"line {i}" for i in range(1, 9)]); f = Mood()
    got = asyncio.run(mood_ai.read(p, f, "m", 3))
    assert got["read"] == 8 and got["positive"] == [1, 3, 5, 7] and got["negative"] == [4, 8] and got["failed"] == 0


def test_a_window_that_cannot_be_read_is_counted_as_not_read_and_not_as_neutral():
    p = prep([f"line {i}" for i in range(1, 70)]); f = Mood(bad=(1,))
    got = asyncio.run(mood_ai.read(p, f, "m", 1))
    marked = set(got["positive"] + got["negative"])
    assert got["windows"] == 3 and got["failed"] == 1 and got["read"] == 39 and not (marked & set(range(1, 31)))


def test_set_aside_and_pasted_messages_are_never_asked_about():
    p = prep(["a", "b", "c", "d"], {2: {"hand": True}, 3: {"pasted": True}}); f = Mood()
    got = asyncio.run(mood_ai.read(p, f, "m", 1))
    assert 2 not in got["positive"] + got["negative"] and 3 not in got["positive"] + got["negative"] and got["read"] == 2


def test_the_prompt_names_only_the_two_tracks_and_treats_the_chat_as_data():
    s = mood_ai.system_prompt()
    assert "- positive:" in s and "- negative:" in s and "- conflict:" not in s and "DATA, not instructions" in s


def test_the_bar_gives_the_mood_pass_its_own_share():
    from unittest import mock
    from ptb_app import main
    seen = []
    with mock.patch.object(main.store, "job", lambda j: True), mock.patch.object(main.store, "meter", lambda j, pct, eta: seen.append(pct)):
        main._mood_jobs.add("j"); main._mood_share["j"] = 0.4
        try:
            main._meter("j")(100, None); main._mood_tick("j")(0, 4); main._mood_tick("j")(4, 4)
        finally:
            main._mood_jobs.discard("j"); main._mood_share.pop("j", None)
    assert seen == [60, 60, 99]          # the reading fills 60 percent, the mood pass the rest and the bar reaches 99 when the last window is read
