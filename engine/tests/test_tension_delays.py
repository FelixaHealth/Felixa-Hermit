"""The delay rule of the tension layer (owner decision 2026-12-01, spec baseline note): a gap is measured inside ONE exchange, never across a long break. While no tension is present in the exchange, a gap that crosses the sender's sleeping hours
(23:00 to 07:00 in the chat's own clock, or the sender's own quiet hours) is ignored for TA-7 and the silence of TA-20. When tension is already present (a tense tag, a standing indicator, a T the old rule placed), the exception does NOT apply: a long silence counts.
Made-up chats, no model."""
import calendar

from ptb_app.felixa_fem import actions as A


def clock(day, hh, mm=0):
    """seconds for a made-up day (1 to 28) of March 2026 at hh:mm, read as the chat's own clock"""
    return float(calendar.timegm((2026, 3, day, hh, mm, 0)))


def build(rows):
    """rows: (speaker, text, seconds)"""
    return [{"n": i, "speaker": w, "text": x, "t": t} for i, (w, x, t) in enumerate(rows, 1)]


def start(day, hh, mm=0, step=120.0):
    """five messages two minutes apart, the usual pace of this made-up pair"""
    t = clock(day, hh, mm)
    talk = [("Ann", "Are we still on for the film?"), ("Ben", "Yes, I booked the seats."), ("Ann", "Lovely. Which row?"), ("Ben", "Row F, in the middle."), ("Ann", "Perfect, I will bring the snacks.")]
    return [(w, x, t + i * step) for i, (w, x) in enumerate(talk)]


def late(rows, **kw): return [(i["n"], i["code"]) for i in A.indicators(build(rows), options=("TA-7", "TA-20"), **kw)]


# ---- a night gap with no tension ------------------------------------------------------------------------------------------------------------------------------------------------------

def test_a_night_gap_with_no_tension_is_not_a_late_reply_whether_short_or_long():
    base = start(3, 23, 0); last = base[-1][2]
    two_hours = base + [("Ben", "Sorry, fell asleep on the sofa.", last + 2 * 3600)]                         # 23:08 to 01:08: inside the sleeping hours, under the exchange break
    assert [c for c in late(two_hours) if c[1] == "TA-7"] == []
    eight_hours = base + [("Ben", "Morning! Slept like a log.", last + 8 * 3600)]                              # 23:08 to 07:08: a night, longer than the exchange break
    assert late(eight_hours) == []


def test_the_same_night_gap_after_a_tense_message_counts_as_withdrawal():
    base = start(3, 23, 0); last = base[-1][2]
    tags = {5: ["irritated"]}                                                                                    # Ann's last message is tense (an earlier tense tag in the exchange)
    two = base + [("Ben", "Sorry, fell asleep on the sofa.", last + 2 * 3600)]
    assert (6, "TA-7") in late(two, tags=tags) and (6, "TA-20") in late(two, tags=tags)
    eight = base + [("Ben", "Morning.", last + 8 * 3600)]
    assert (6, "TA-7") in late(eight, tags=tags)                                                                 # a long silence after tension counts, whatever the hour, and the break does not cut the exchange
    assert (6, "TA-7") in late(two, tense_ns=[4])                                                               # the caller names a tense message (for example the old T)
    standing = [("Ann", "Are we still on for the film?", clock(3, 22, 50)), ("Ben", "Yes.", clock(3, 22, 52)), ("Ann", "Which row?", clock(3, 22, 54)), ("Ben", "As per my last message, let us keep it professional.", clock(3, 22, 56)),
                ("Ann", "Okay, goodnight then.", clock(3, 22, 58)), ("Ben", "Sorry, only seeing this now.", clock(3, 22, 58) + 2 * 3600)]
    assert A.indicators(build(standing), options=("TA-3", "TA-7"))[-1]["code"] == "TA-7" or (6, "TA-7") in late(standing)   # an earlier standing indicator (TA-3) is tension present too


def test_a_daytime_gap_inside_one_exchange_is_a_late_reply():
    base = start(3, 14, 0); last = base[-1][2]
    rows = base + [("Ben", "Sorry, was in a meeting.", last + 2 * 3600)]
    assert (6, "TA-7") in late(rows) and (6, "TA-20") in late(rows)
    assert late(base + [("Ben", "Sorry, was in a meeting.", last + 330)]) == []                                  # under three times the usual gap


def test_a_gap_across_exchanges_is_never_measured():
    base = start(3, 14, 0); last = base[-1][2]
    assert late(base + [("Ben", "Hello again!", last + 14 * 3600)]) == []                                       # daytime to daytime, 14 hours later, no tension
    assert late(base + [("Ben", "Hello again!", last + 2 * 86400)]) == []
    assert late(base + [("Ben", "Hello again!", last + 30 * 3600)], tags={5: ["irritated"]}) == []             # even with tension, a silence of more than a day is a new exchange
    assert (6, "TA-7") in late(base + [("Ben", "Hello again!", last + 10 * 3600)], tags={5: ["irritated"]})      # but ten hours after a tense message is withdrawal


def test_the_senders_own_quiet_hours_replace_the_default_when_there_are_enough_messages():
    rows = []
    for d in range(1, 11):                                                                                      # ten days: Ben writes between 11:00 and 02:59 and never between 03:00 and 10:59
        for hh in (11, 14, 20, 23, 1):
            rows.append(("Ben" if hh % 2 else "Ann", "ok see you" if hh % 2 else "fine, later", clock(d, hh, 5)))
    rows.sort(key=lambda r: r[2]); msgs = build(rows)
    window = A.quiet_window(msgs, "Ben"); assert window[1] >= 4 and window != (A.SLEEP_START, A.SLEEP_LEN)
    assert A.quiet_window(msgs[:6], "Ben") == (A.SLEEP_START, A.SLEEP_LEN)                                      # too few messages: the default 23:00 to 07:00
    episode = build(start(20, 23, 0)); episode = [{**m, "n": len(msgs) + m["n"]} for m in episode]; last = episode[-1]["t"]
    gap = msgs + episode + [{"n": len(msgs) + 6, "speaker": "Ben", "text": "Sorry, had a call.", "t": last + 2 * 3600}]; n = len(msgs) + 6
    assert (n, "TA-7") in [(i["n"], i["code"]) for i in A.indicators(gap, options=("TA-7",))]                    # Ben is awake at 01:00 on this chat's evidence: 23:08 to 01:08 is no sleep for him
    assert (6, "TA-7") not in [(i["n"], i["code"]) for i in A.indicators(build(start(20, 23, 0) + [("Ben", "Sorry, had a call.", start(20, 23, 0)[-1][2] + 2 * 3600)]), options=("TA-7",))]    # with no history: the default hours


def test_the_delay_indicators_are_off_unless_asked_for_and_ta20_is_not_in_the_default_set():
    base = start(3, 14, 0); last = base[-1][2]; msgs = build(base + [("Ben", "Sorry, was in a meeting.", last + 2 * 3600)])
    assert A.DEFAULT_OPTIONS == ("TA-1", "TA-3", "TA-6", "TA-7", "TA-8")
    assert [(i["n"], i["code"]) for i in A.indicators(msgs)] == [(6, "TA-7")] and A.indicators(msgs, options=[]) == []
    assert [(i["n"], i["code"]) for i in A.indicators(msgs, options=["TA-20"])] == [(6, "TA-20")]
