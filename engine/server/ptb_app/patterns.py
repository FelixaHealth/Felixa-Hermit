"""The pattern library: named relational patterns, each described in plain words.

A pattern is a way messages answer each other, for example "one side asks, the other says no, the first asks again". The library says, for each one:
  - roles: who plays which part (a role is a part in the exchange, never a type of person)
  - mechanism: 3 to 6 generic steps, in order
  - function: what the pattern does in the exchange (the messages, not a person's wishes)
  - why it can feel confusing, other harmless explanations, and what to check
  - step_defs: the steps a detector or an AI may report for a real chat. A step has a key, the role that plays it, a short label for the diagram and a sentence with {who} (and {other}).
  - the categories (of the 12 Focus questions) it belongs to

Nothing here names or labels a person. Nothing here says what a person thinks, wants or means. `tests/test_patterns.py` checks the wording."""
from __future__ import annotations
from typing import Any

from . import categories

CONFIDENCE_ORDER = ("possible", "likely", "clear")


def _p(key, name, definition, roles, mechanism, function, why, alternatives, check, cats, steps, min_steps=2, short=""):
    return {"key": key, "name": name, "definition": definition, "roles": [{"key": k, "label": l} for k, l in roles], "mechanism": list(mechanism), "function": function,
            "why_confusing": why, "alternatives": list(alternatives), "what_to_check": list(check), "categories": [categories.ID_OF[c] for c in cats],
            "step_defs": [{"key": k, "role": r, "label": lab, "text": t} for k, r, lab, t in steps], "min_steps": min_steps, "short": short or name.lower()}


LIBRARY: list[dict[str, Any]] = [
    _p("pressure_loop", "Pressure loop after a no",
       "One side asks, the other side says no or not now, and the first side asks again.",
       [("asking", "the one asking"), ("answering", "the one answering")],
       ["One side asks for something, such as a meeting or an answer.", "The other side says no, not now, or not like this.", "The first side asks again, often with the word please.",
        "The other side has to say no again.", "The loop repeats until one side gives in or stops."],
       "It makes the other side answer the same question many times, so saying no costs more each time.",
       "Each single ask can look polite. The weight comes from the repeats after a clear answer.",
       ["The one asking may not have understood the answer.", "The one asking may be very keen and not see how it lands.", "The answers may have been unclear, so the question stayed open."],
       ["Was the first answer clear?", "Did the asks stop after a clear no, or go on?", "Did anything change between the asks, or was it the same ask?"],
       ["pressure", "influence"],
       [("ask", "asking", "Asks", "{who} asks for something"), ("decline", "answering", "Says no or not now", "{who} says no, not now, or not like this"),
        ("reask", "asking", "Asks again", "{who} asks again"), ("stepback", "answering", "Steps back", "{who} says clearly that they are stepping back"),
        ("ask_after", "asking", "Asks anyway", "{who} keeps asking after the step back")], 3, "a loop of asking after a no"),
    _p("asking_after_stepback", "Asking on after a clear step back",
       "One side says clearly that they are stepping back, and the other side asks again anyway.",
       [("asking", "the one asking on"), ("answering", "the one who stepped back")],
       ["One side says clearly that they are stepping back or are not open to this.", "The other side asks or invites anyway, soon after.", "The step back is not taken as an answer.",
        "The one who stepped back has to say it again.", "The asks go on."],
       "It treats a clear no as if it had not been said. The one who stepped back has to hold the line alone.",
       "Each ask can sound friendly, so it is hard to point to the moment a line was crossed.",
       ["The one asking may not have seen the step back.", "They may hope the step back was only for a moment.", "They may not have understood how clear it was."],
       ["Was the step back clear and in plain words?", "How soon did the next ask come?", "Did the one who stepped back change their mind later, with warm words?"],
       ["pressure", "influence"],
       [("stepback", "answering", "States a limit", "{who} says clearly that they are stepping back"), ("ask_after", "asking", "Asks anyway", "{who} asks after the step back"),
        ("stepback_again", "answering", "Says it again", "{who} says again that they are stepping back"), ("ask_again", "asking", "Asks again", "{who} asks again after the step back")], 2,
       "asks that go on after a clear step back"),
    _p("pursue_withdraw", "Pursue and withdraw",
       "One side reaches out again and again while the other side holds back.",
       [("pursuer", "the one reaching out"), ("withdrawer", "the one holding back")],
       ["One side reaches out with a question, a plan or warm words.", "The other side answers with distance, a short reply, or a delay.", "The first side reaches out again, a little harder.",
        "The other side holds back again.", "Each move makes the other move more."],
       "It sets up a chase. The more one side reaches, the more the other side holds back, and the reverse.",
       "Both sides can feel they are only reacting to the other one.",
       ["The one holding back may need more time or space.", "The one reaching out may feel unsure and want a clear answer.", "Their daily lives may not fit together right now."],
       ["Who starts each round?", "Is there a talk about the pace that both sides want?", "Do the quiet replies come with a reason?"],
       ["dependency", "influence"],
       [("reach", "pursuer", "Reaches out", "{who} reaches out"), ("holdback", "withdrawer", "Holds back", "{who} answers with distance or a short reply"),
        ("reach_again", "pursuer", "Reaches again", "{who} reaches out again")], 3, "one side reaching while the other holds back"),
    _p("push_pull", "Push and pull",
       "One side moves close with warm words, then moves away, then close again.",
       [("mover", "the one moving close and away"), ("other", "the one on the other end")],
       ["The message pulls close: warm words, praise, or longing.", "Later messages keep distance: busy, unsure, or vague.", "The other side reaches out to close the gap.",
        "Warm words come again.", "The cycle repeats."],
       "It keeps the other person hopeful and engaged while nothing is committed.",
       "Each warm message feels real, and each cool message feels like a small loss. It is hard to tell where things stand.",
       ["The person may really be busy or have a lot going on.", "The person may be unsure about their own plans.", "Their situation may change from day to day."],
       ["Do the warm words ever lead to a plan that really happens?", "Are the cool moments explained clearly?", "What would make things clear for both sides?"],
       ["dependency", "manipulation"],
       [("pull", "mover", "Moves close", "{who} says something warm or close"), ("distance", "mover", "Moves away", "{who} keeps distance, cancels, or stays vague"),
        ("chase", "other", "Reaches out", "{who} reaches out to close the gap")], 3, "warm words that alternate with distance"),
    _p("guilt_cycle", "Guilt cycle",
       "After a no, the asking side shows hurt or loss, and then asks again.",
       [("asking", "the one asking"), ("answering", "the one answering")],
       ["One side asks.", "The other side says no or not now.", "The first side answers with hurt, loss, or what the other side \"owes\".", "The other side softens, explains, or says sorry.",
        "The ask comes back."],
       "It puts the weight of the no on the one who said it. A no then feels like causing pain.",
       "The hurt may be real, so it is hard to tell a sad message from a message that works as pressure.",
       ["The person may be truly sad about the no.", "The person may be tired and say things in a rush.", "It may be a joke or a way to cope."],
       ["Does the hurt come right after each no?", "Does the ask come back after the other side softens?", "Is the other side now explaining or saying sorry for a no they meant?"],
       ["manipulation", "pressure"],
       [("ask", "asking", "Asks", "{who} asks for something"), ("decline", "answering", "Says no or not now", "{who} says no or not now"),
        ("guilt", "asking", "Shows hurt or loss", "{who} says what the no costs them"), ("soften", "answering", "Softens or explains", "{who} softens, explains, or says sorry"),
        ("reask", "asking", "Asks again", "{who} asks again")], 3, "hurt shown after a no"),
    _p("love_bombing", "Intensity surge",
       "A burst of very strong praise or affection, much more than the exchange had before.",
       [("sender", "the one sending the surge"), ("receiver", "the one receiving it")],
       ["Warm words arrive in a burst: great praise, longing, big claims.", "The words are stronger than the way the two sides knew each other so far.", "The other side feels special and may answer warmly.",
        "A request or a wish for more closeness often sits next to the warmth."],
       "It makes closeness feel fast and big. It can make it harder to slow down or ask for time.",
       "Strong affection feels good, and it may be fully honest.",
       ["The person may simply be excited and open.", "They may write in a warm, big style with everyone.", "The two sides may truly feel close already."],
       ["Does the other side match the warmth, or feel rushed?", "Did the warm words come before a request?", "Is the pace comfortable for both sides?"],
       ["dependency", "influence"],
       [("pull", "sender", "Warm words", "{who} sends warm or flattering words"), ("intense", "sender", "Very strong words", "{who} sends very strong words of affection or praise"),
        ("reply", "receiver", "Replies", "{who} replies"), ("more", "sender", "More of it", "{who} sends more warm words")], 3, "a burst of strong warmth"),
    _p("intermittent_reward", "Unpredictable warmth",
       "Warm replies come at unpredictable times between cool or vague ones.",
       [("waiting", "the one waiting for warmth"), ("replier", "the one replying")],
       ["One side reaches out.", "The reply is cool, short, or vague.", "The first side tries again.", "A warm reply comes.", "The next reply is cool again, so the first side keeps trying."],
       "It keeps the other person trying, because the warm reply could come any time.",
       "A warm reply is a relief, so it stands out and is easy to wait for.",
       ["The one replying may be busy at some times and free at others.", "Their mood may change with their day.", "They may be unsure how they feel."],
       ["Is there a rhythm to the warm and cool replies?", "Are the cool replies explained?", "Does the reaching out get easier or harder with time?"],
       ["dependency", "manipulation"],
       [("chase", "waiting", "Reaches out", "{who} reaches out"), ("cool", "replier", "Cool reply", "{who} replies in a cool, short, or vague way"),
        ("warm", "replier", "Warm reply", "{who} replies warmly")], 3, "warmth that comes and goes without a pattern"),
    _p("future_faking", "Promises without follow-through",
       "Plans and promises are made, but the thing promised does not happen.",
       [("promiser", "the one promising"), ("waiting", "the one waiting")],
       ["A promise or plan is made: soon, definitely, next time.", "The other side agrees or waits.", "The day comes and nothing is handed over, or the plan is dropped.",
        "The other side asks about it.", "A new promise comes."],
       "It keeps hope alive and the other side waiting, while nothing is committed.",
       "Each promise sounds sincere. It takes a while to see that the earlier ones were not kept.",
       ["Life or work may have got in the way.", "The person may mean well and be bad at planning.", "The promise may have been kept in a part of the chat that we cannot see."],
       ["Which promises were kept?", "Was a new date set each time something was dropped?", "Is there a plain reason for each change?"],
       ["hiding", "trust"],
       [("promise", "promiser", "Promises", "{who} promises or plans something"), ("accept", "waiting", "Agrees", "{who} agrees or waits"),
        ("chase", "waiting", "Asks about it", "{who} asks about it"), ("drop", "promiser", "Drops or delays", "{who} cancels, delays, or does not follow through"),
        ("promise_again", "promiser", "Promises again", "{who} promises again")], 2, "plans that do not happen"),
    _p("moving_goalposts", "Moving the goalposts",
       "A request is met, and then a new or bigger request replaces it.",
       [("asking", "the one asking"), ("answering", "the one answering")],
       ["One side asks for something.", "The other side does it.", "The first side says it is not enough, or adds a new step.", "The other side tries again.", "The finish line moves again."],
       "It means the answer is never \"done\". The other side keeps working and the target keeps moving.",
       "Each new request can sound fair on its own.",
       ["The first request may have been unclear.", "New facts may have come up.", "The one asking may have changed their mind for a good reason."],
       ["Was the first request clear and was it met?", "Is the new request something new, or the same one in other words?", "Is there a point where it would be enough?"],
       ["hiding", "pressure"],
       [("ask", "asking", "Asks", "{who} asks for something"), ("comply", "answering", "Does it", "{who} does what was asked"),
        ("raise", "asking", "Asks for more", "{who} says it is not enough or adds a new request")], 3, "a request that keeps growing"),
    _p("side_channel", "Side channel and secrecy",
       "A request to keep something quiet or to talk in a private place.",
       [("speaker", "the one asking for quiet"), ("listener", "the one listening")],
       ["Something is shared, often about other people.", "A request follows: keep this between us, do not tell, or let us talk elsewhere.", "The listener now holds something they cannot check with others.",
        "The private frame can repeat."],
       "It makes the listener the keeper of a secret. That can set them apart from others in the group.",
       "Privacy is normal and often kind, so it is hard to tell when quiet is a problem.",
       ["It may be a private matter, a surprise, or a gift.", "The person may truly need privacy.", "It may be about something that is not theirs to share."],
       ["Why does it need to stay quiet?", "Would it be fine if others knew?", "Does the quiet request come with news about other people?"],
       ["hiding", "exclusion"],
       [("share", "speaker", "Shares something", "{who} shares something"), ("keep", "speaker", "Asks for quiet", "{who} asks to keep it quiet or to talk in private"),
        ("react", "listener", "Replies", "{who} replies")], 1, "a request to keep things quiet"),
    _p("insinuation", "Hints about other people",
       "Hints that someone else cannot be trusted, with no clear source or proof.",
       [("speaker", "the one dropping hints"), ("listener", "the one hearing them")],
       ["A hint is made about a third person: I heard, they pretend, I doubt.", "No clear source or fact is given.", "The listener starts to wonder.", "More hints follow.",
        "The listener's view of the third person may shift."],
       "It changes how the listener sees a third person, without giving facts to check.",
       "A hint is easy to deny later, and it is hard to answer a hint.",
       ["The person may be worried and think aloud.", "They may have a real reason they cannot share.", "They may be repeating gossip without thinking."],
       ["Is a source or fact given?", "Can the hint be checked with the person it is about?", "Does the hint come with a request?"],
       ["trust", "reputation", "conflict"],
       [("hint", "speaker", "Drops a hint", "{who} hints that someone else cannot be trusted"), ("react", "listener", "Replies", "{who} replies or asks"),
        ("hint_again", "speaker", "Hints again", "{who} hints again")], 1, "hints about other people"),
    _p("boundary_testing", "Boundary testing in small steps",
       "After a limit is set, the next asks are smaller or different, each one close to the limit.",
       [("asking", "the one asking"), ("answering", "the one answering")],
       ["One side asks.", "The other side sets a limit.", "The first side asks for a smaller or different step, such as just once or just a coffee.", "The limit is set again.",
        "Another step follows, each one close to the line."],
       "It turns one big no into many small ones. Each small no feels harsh to say.",
       "A small ask sounds fair, so the limit seems petty.",
       ["The one asking may be looking for a way that works for both.", "They may not have understood the limit.", "They may be nervous and keep trying."],
       ["Was the limit clear?", "Is each new ask really different, or the same one made smaller?", "Did the asks cross a line that was named?"],
       ["pressure"],
       [("ask", "asking", "Asks", "{who} asks for something"), ("limit", "answering", "Sets a limit", "{who} sets a limit"),
        ("small", "asking", "Asks for less", "{who} asks for a smaller or different step"), ("limit_again", "answering", "Limit again", "{who} sets the limit again"),
        ("cross", "asking", "Goes past it", "{who} goes past the limit that was named")], 3, "small asks next to a limit"),
    _p("hot_cold", "Mixed signals",
       "Warm words and cool or clear-no words come from the same side, one after the other.",
       [("sender", "the one sending mixed signals"), ("other", "the one on the other end")],
       ["A warm message arrives.", "A cool, distant, or clear-no message follows.", "The other side has to work out what is meant.", "Warm words come again.", "The mix repeats."],
       "It makes it hard for the other side to know where things stand.",
       "Both parts can be true at the same time. Someone can like a person and still say no.",
       ["The person may like the other and still need a limit.", "Their feelings may be mixed.", "Their life may be complicated right now."],
       ["Is the clear part of the message easy to find?", "Does the other side act on the warm part or on the limit?", "Do both sides send mixed signals?"],
       ["dependency"],
       [("warm", "sender", "Warm", "{who} sends something warm"), ("cool", "sender", "Cool or clear no", "{who} sends something cool, distant, or a clear no"),
        ("warm_again", "sender", "Warm again", "{who} sends something warm again")], 3, "warm and cool messages mixed together"),
    _p("deflect_clarity", "Dodging a request for clarity",
       "One side asks for a clear answer. The reply moves to another topic and the question stays open.",
       [("asking", "the one asking for clarity"), ("answering", "the one answering")],
       ["One side asks for a clear answer, plan, or status.", "The reply asks a question back, makes a joke, or turns to something else.", "The question stays open.",
        "The first side asks again, in other words.", "The reply moves away again."],
       "It keeps things unclear. The one asking has to guess.",
       "The reply is friendly, so it can feel rude to ask a third time.",
       ["The person may not know the answer yet.", "They may not have seen the question.", "It may be hard for them to talk about."],
       ["Was the question answered later?", "Did the reply say why an answer is hard?", "What would a clear answer look like to both sides?"],
       ["hiding"],
       [("request", "asking", "Asks for clarity", "{who} asks for a clear answer"), ("deflect", "answering", "Changes the subject", "{who} replies without answering"),
        ("request_again", "asking", "Asks again", "{who} asks again")], 2, "questions that stay open"),
    _p("bargaining", "Bargaining and incentives",
       "After a no, something is offered in return for a yes.",
       [("asking", "the one asking"), ("answering", "the one answering")],
       ["One side asks.", "The other side says no or not now.", "The first side offers something in return: a treat, a favour, a deal.", "The offer makes the no look like a loss.", "The ask comes back."],
       "It turns a no into a trade. The other side now has to refuse the offer too.",
       "Offers are often kind, so it is easy to feel rude saying no.",
       ["It may be a friendly gesture.", "The person may be looking for a deal that works for both.", "They may not see that the offer adds pressure."],
       ["Does the offer answer the reason for the no?", "Would the offer be made if the answer were yes?", "Is it fine to turn it down?"],
       ["manipulation", "pressure"],
       [("ask", "asking", "Asks", "{who} asks for something"), ("decline", "answering", "Says no or not now", "{who} says no or not now"),
        ("offer", "asking", "Offers something", "{who} offers something in return"), ("react", "answering", "Replies", "{who} replies")], 2, "an offer in return for a yes"),
    _p("charm_then_ask", "Charm, then ask",
       "Praise or warmth comes right before a request, again and again.",
       [("speaker", "the one praising and asking"), ("other", "the one answering")],
       ["Warm praise arrives.", "A request follows at once: a favour, money, a contact, a meeting.", "The reply is warm, and the request is hard to refuse.", "The pair comes back later."],
       "It puts the request inside a warm moment. Saying no then feels like breaking the mood.",
       "Praise can be sincere, and a request can be fair. It is the pairing, again and again, that is worth a look.",
       ["The person may be friendly by nature.", "They may ask for help when they feel close.", "The praise may be true."],
       ["Would the request feel fine without the praise?", "Does the praise come only before requests?", "What happens when the answer is no?"],
       ["influence", "manipulation"],
       [("praise", "speaker", "Praises", "{who} sends praise or warm words"), ("ask", "speaker", "Asks for something", "{who} asks for something"), ("react", "other", "Replies", "{who} replies")], 2,
       "praise next to a request"),
    _p("blame_shifting", "Turning it back",
       "One side raises a worry, and the reply turns the blame back on them.",
       [("raising", "the one raising a worry"), ("answering", "the one answering")],
       ["One side says something bothers them or asks why.", "The reply does not answer. It says the first side caused it or is too sensitive.", "The first side now explains or defends.", "The first worry is lost.",
        "It happens again next time."],
       "It moves the topic from what happened to who is at fault. The first worry is not looked at.",
       "The reply can sound reasonable, so the first side may start to doubt the worry.",
       ["The person may feel attacked and defend themselves.", "Both sides may feel the other started it.", "The person may be tired or stressed."],
       ["Was the first worry answered?", "Did anyone say sorry or look at their part?", "Who ended up explaining?"],
       ["hiding", "provocation"],
       [("concern", "raising", "Raises a worry", "{who} raises a worry"), ("blame", "answering", "Turns it back", "{who} turns the blame back or says the worry is too much"),
        ("concern_again", "raising", "Raises it again", "{who} raises the worry again")], 2, "worries that are turned back"),
    _p("silence_pressure", "Pressure by silence or coldness",
       "A cold reply or a long silence follows a request or a worry, and the other side moves to fix it.",
       [("raising", "the one who raised it"), ("silent", "the one who goes quiet")],
       ["One side asks or raises a worry.", "The reply is very short and cold, or nothing comes for a long time.", "The first side feels the gap and says sorry or asks if all is fine.",
        "The first side gives way or drops the topic."],
       "It makes the quiet speak. The first side often gives way to end it.",
       "Silence has no words, so it is hard to point to.",
       ["The person may be busy, tired, or away from their phone.", "They may need time to think.", "They may not like to argue by message."],
       ["Was there a reason for the quiet?", "Who ended it, and how?", "Was the first worry ever answered?"],
       ["exclusion", "manipulation"],
       [("raise", "raising", "Asks or raises", "{who} asks or raises a worry"), ("cold", "silent", "Cold or quiet", "{who} replies coldly or does not reply for a long time"),
        ("yield", "raising", "Says sorry or asks again", "{who} says sorry, checks in, or gives way")], 3, "cold replies or silence"),
    _p("isolation_nudging", "Nudging away from other people",
       "Remarks that other people in someone's life are not good for them, or questions about who they see.",
       [("speaker", "the one making the remarks"), ("listener", "the one hearing them")],
       ["A remark about friends, family, or colleagues: they do not understand you.", "A question about who the person sees or where they were.", "A wish to be the one who understands.",
        "More remarks follow.", "The listener may spend less time with others."],
       "It narrows the listener's circle. Fewer other voices are left.",
       "A remark like this can sound like care.",
       ["The person may truly worry about the listener.", "They may have had a bad experience with those people.", "They may feel left out."],
       ["Is a reason given that can be checked?", "Does the remark come with a request to see less of others?", "Do others in the person's life say the same?"],
       ["exclusion", "dependency"],
       [("nudge", "speaker", "Remarks on others", "{who} says other people are not good for the listener or asks who they see"), ("react", "listener", "Replies", "{who} replies"),
        ("nudge_again", "speaker", "Again", "{who} makes another remark")], 1, "remarks about other people in someone's life"),
    _p("reframe_no", "Turning a no into a test",
       "After a no, the reply treats it as a test, a phase, or something to try again.",
       [("asking", "the one asking"), ("answering", "the one answering")],
       ["One side asks.", "The other side says no or not now.", "The first side treats the no as a test, a mood, or a one-time thing: let us see.", "The no is no longer taken as an answer.", "The ask comes back."],
       "It changes what the no means. It is no longer an answer. It becomes a step on the way to yes.",
       "It can sound light or playful, so the no is hard to repeat without seeming harsh.",
       ["The person may be joking.", "They may be unsure the no was meant.", "They may like to keep things light."],
       ["Was the no clear?", "Was the no taken as an answer?", "Does the other side have to say it again?"],
       ["pressure", "manipulation"],
       [("ask", "asking", "Asks", "{who} asks for something"), ("decline", "answering", "Says no or not now", "{who} says no or not now"),
        ("reframe", "asking", "Calls it a test", "{who} treats the no as a test or a phase"), ("reask", "asking", "Asks again", "{who} asks again")], 3, "a no treated as a test"),
    _p("apology_repeat", "Sorry, then again",
       "A remark goes further than the moment, a quick sorry follows, and then the same kind of remark comes back.",
       [("speaker", "the one saying it"), ("other", "the one hearing it")],
       ["A remark goes further than the talk so far, such as something physical or very personal.", "A quick sorry or a \"just dreaming\" follows, as if it were a slip.",
        "The other side has to decide: answer, joke, or let it pass.", "The same kind of remark comes back, often a little stronger.", "The cycle can repeat."],
       "The sorry makes the remark look like a slip, so it is hard to object to. Yet the remark is said, and then said again.",
       "A sorry sounds kind, so it feels unfair to mind. Both sides may also be joining in the fun.",
       ["The person may get carried away and feel embarrassed.", "It may be playful talk that both sides enjoy.", "The person may not know where the line is for the other side."],
       ["Did the other side join in, or try to change the subject?", "Did the remarks stop after the sorry, or come back?", "Is the pace comfortable for both sides?"],
       ["pressure", "manipulation"],
       [("go_further", "speaker", "Goes further", "{who} says something physical or very personal"), ("sorry", "speaker", "Says sorry", "{who} says sorry or takes it back"),
        ("reply", "other", "Replies", "{who} replies"), ("again", "speaker", "Says it again", "{who} says something like it again")], 3, "a remark, a sorry, and the remark again"),
    _p("probing", "Questions about money or ownership",
       "Questions about a payment, a fee or who owns what come up again and again, often in a light or warm tone.",
       [("asker", "the one asking"), ("answerer", "the one answering")],
       ["A friendly or light message comes first.", "A question follows about money, a payment, or who owns what.", "The other side answers and shares a fact.",
        "A second question or a hint about the same money comes later.", "The talk keeps returning to who has what."],
       "It brings the talk back to money and ownership again and again, inside a friendly chat. The other side hands over facts one at a time.",
       "Each question can sound light or caring, so it is easy to answer without counting how many there were.",
       ["The person may need the facts for their own work.", "They may be checking in on a friend.", "Money may simply be part of the shared project."],
       ["Does each question have a clear reason?", "Would the questions sound the same without the warm tone?", "Is it fine to say you prefer not to answer?"],
       ["trust", "influence"],
       [("probe", "asker", "Asks about money", "{who} asks about money, a payment, or who owns what"), ("answer", "answerer", "Answers", "{who} answers"),
        ("probe_again", "asker", "Asks again", "{who} asks about money or ownership again"), ("follow_up", "asker", "Adds a hint", "{who} adds a hint about the same money")], 2,
       "questions about money or who owns what"),
]

# What kind of move a step is, for the little pictures on the page (an icon, a colour and a word, never colour alone):
#   pull    warm words, a move toward the other side        push     distance, a move away          ask      a request or an invitation        limit    a no, a limit, a step back
#   guilt   what a no costs the speaker                      promise  a promise, a plan or an offer   deflect  a reply that moves away from the point        other    anything else
STEP_TYPE_NAMES = ("pull", "push", "ask", "limit", "guilt", "promise", "deflect", "other")
STEP_TYPES: dict[str, dict[str, str]] = {
    "pressure_loop": {"ask": "ask", "decline": "limit", "reask": "ask", "stepback": "limit", "ask_after": "ask"},
    "asking_after_stepback": {"stepback": "limit", "ask_after": "ask", "stepback_again": "limit", "ask_again": "ask"},
    "pursue_withdraw": {"reach": "ask", "holdback": "push", "reach_again": "ask"},
    "push_pull": {"pull": "pull", "distance": "push", "chase": "ask"},
    "guilt_cycle": {"ask": "ask", "decline": "limit", "guilt": "guilt", "soften": "pull", "reask": "ask"},
    "love_bombing": {"pull": "pull", "intense": "pull", "reply": "other", "more": "pull"},
    "intermittent_reward": {"chase": "ask", "cool": "push", "warm": "pull"},
    "future_faking": {"promise": "promise", "accept": "other", "chase": "ask", "drop": "push", "promise_again": "promise"},
    "moving_goalposts": {"ask": "ask", "comply": "other", "raise": "ask"},
    "side_channel": {"share": "other", "keep": "other", "react": "other"},
    "insinuation": {"hint": "other", "react": "other", "hint_again": "other"},
    "boundary_testing": {"ask": "ask", "limit": "limit", "small": "ask", "limit_again": "limit", "cross": "push"},
    "hot_cold": {"warm": "pull", "cool": "push", "warm_again": "pull"},
    "deflect_clarity": {"request": "ask", "deflect": "deflect", "request_again": "ask"},
    "bargaining": {"ask": "ask", "decline": "limit", "offer": "promise", "react": "other"},
    "charm_then_ask": {"praise": "pull", "ask": "ask", "react": "other"},
    "blame_shifting": {"concern": "other", "blame": "deflect", "concern_again": "other"},
    "silence_pressure": {"raise": "ask", "cold": "push", "yield": "other"},
    "isolation_nudging": {"nudge": "other", "react": "other", "nudge_again": "other"},
    "reframe_no": {"ask": "ask", "decline": "limit", "reframe": "deflect", "reask": "ask"},
    "apology_repeat": {"go_further": "pull", "sorry": "other", "reply": "other", "again": "pull"},
    "probing": {"probe": "ask", "answer": "other", "probe_again": "ask", "follow_up": "other"},
}

BY_KEY: dict[str, dict] = {p["key"]: p for p in LIBRARY}
KEYS = tuple(p["key"] for p in LIBRARY)
for _p_ in LIBRARY:
    for _s_ in _p_["step_defs"]: _s_["type"] = STEP_TYPES.get(_p_["key"], {}).get(_s_["key"], "other")
    _p_["step_by_key"] = {s["key"]: s for s in _p_["step_defs"]}
    _p_["role_keys"] = [r["key"] for r in _p_["roles"]]


def get(key: str) -> dict | None:
    return BY_KEY.get(key)


def role_label(key: str, role: str) -> str:
    p = BY_KEY.get(key)
    return next((r["label"] for r in p["roles"] if r["key"] == role), role) if p else role


def step_text(key: str, step: str, who: str, other: str = "the other side") -> str:
    p = BY_KEY.get(key); s = p["step_by_key"].get(step) if p else None
    return s["text"].format(who=who, other=other) if s else f"{who} writes a message in this pattern"


def step_type(key: str, step: str) -> str:
    """The kind of move a step is: pull, push, ask, limit, guilt, promise, deflect or other (see STEP_TYPES)."""
    p = BY_KEY.get(key); s = p["step_by_key"].get(step) if p else None
    return s["type"] if s else "other"


def step_label(key: str, step: str) -> str:
    p = BY_KEY.get(key); s = p["step_by_key"].get(step) if p else None
    return s["label"] if s else step


def generic(key: str) -> dict:
    """The library entry for the page: no personal text. Used by GET /api/options and the 'How this pattern works' expander."""
    p = BY_KEY[key]
    return {"key": p["key"], "name": p["name"], "definition": p["definition"], "roles": p["roles"], "mechanism": p["mechanism"], "function": p["function"], "why_confusing": p["why_confusing"],
            "alternatives": p["alternatives"], "what_to_check": p["what_to_check"], "categories": p["categories"],
            "steps": [{"key": s["key"], "role": s["role"], "label": s["label"], "type": s["type"]} for s in p["step_defs"]]}


def options() -> list[dict]:
    return [generic(k) for k in KEYS]
