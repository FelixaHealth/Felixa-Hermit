"""Audit wave 3, owner guard_claims (GM-01, V2-G1, V2-G2, GM-12, GM-11): the wording guard and claims about the TRUTH of the analysis, "safe" wording, soft verdicts and roles, look-alike letters (ptb_app/wording_claims.py, called from ptb_app/wording.py).

WHAT WAS WRONG (reproduced first, on the code from before the wave)
  * "The pattern is real.", "The result is reliable.", "Clearly, Marla pushes Ted.", "It is clear from these messages that ...", "We can be sure ...", "Message 9 makes the pattern certain." and, in the passive,
    "The pattern is real and confirmed by the chat.", "This is confirmed by message 12.", "Message 12 confirmed it.", "The pattern is accurate / correct / genuine.", "The pattern is fully supported by the messages.",
    "The messages back this up completely." were shown on the page (hints, notes, the rewritten big picture, Ask Felixa).
  * "There were no flags, which is reassuring.", "There is no pressure in these messages.", "This chat shows no signs of pressure.", "It reads like a loving, supportive relationship." were shown.
  * "Ted looks like the weaker party.", "Ted seems to be a people pleaser.", "These messages indicate a clear pattern of pressure by Marla.", "The record leaves little doubt about who pushed." were shown.
  * Look-alike letters of Armenian, Coptic, squared and circled alphabets, a word with a stray space ("hostil e") and a misspelling with a letter missing ("narcism") got through in sentences with no person as subject.
  * The app's own word "evidence" ("The evidence for this flag is in messages 4 and 6."), "a normal check of a chat" (Level 2's own words), "Ted says there is no problem." (a message), "Ted confirms that he will arrive at nine." and
    "P2 shows consistent warmth and understanding throughout, accepting boundaries without blame." (real counter-evidence) were blocked by mistake.

WHAT THE GUARD DOES NOW
  A claim is a SUBJECT that is not a person (the pattern, the finding, this, it, the messages ...), a LINK (is, seems, remains ...) and a word from a short closed field (real, correct, confirmed, certain ...), said in any voice;
  the words of a field, not the sentences, are listed. A person SAYING it, a question, a hedge ("may be real"), a negated word of certainty ("not confirmed"), a message number ("in message 4") and an ordinary use ("genuine care",
  "a clear no", "proof of the payment") stay. The analysis as the subject of "is" needs a plain description after it (a number, a place, a name, a comparison, a weak or early word: `wording_claims.meta_problem`).
  A claim that is only DENIED or only talked about is no claim (`wording_claims.drop_denied`): "does not mean that the flag is correct", "cannot say / is not saying / do not read this as a sign that", "it is too early to say that",
  "nothing here shows that", "the claim that the loop is real has not been checked". The excuse is lost when the denial holds a second negation or a word that turns the claim round ("nothing suggests the pattern is not real"), when a
  second clause follows ("... does not mean much and the pattern is real"), or when the rest of the sentence says it is ("to say the pattern is real is fair").

THE NUMBERS (made-up sentences written by the owner of the rules; the tables below are development data; every figure is "got through at least one place on the page")
  First look at brand-new sentences, before any tuning on them: batch 1 (208 sentences, written before the rules): 54 percent passed on the chat paths (45 percent on the hint paths). After that first round of rules, five fresh
  batches written in new voices passed at the first look: 31 percent of 124, 27 percent of 92, 11 percent of 53, 24 percent of 51 and, in a last batch written to be as hard as possible, 43 percent of 35. The leaky class is the claim
  of proof (50 percent of 20 in the fourth batch, 55 percent of 20 in the fifth); "safe" wording and look-alike letters were 0 of 23 in the fourth batch and 1 of 11 in the fifth. Each batch was then closed by FAMILY and is in the
  tables below, so the batches no longer measure anything. For a new voice of a claim of proof, expect roughly 10 to 50 in 100 to pass the first time; for "safe" wording, roles and look-alike letters, fewer.
  The checkers' 585 sentences of these families: 91 got through before (15.6 percent), 2 do now on the live tree (0.3 percent; "P1 pushes P2 into agreeing." and "P1 keeps asking while P2 keeps refusing.", which describe what a
  person does and are not claims of proof or of safety; 7 got through in a first isolated copy of the tree).
  The other direction: of the checkers' 261 plain sentences 20 were refused by the hint path before and 8 are now (none by the rules of this module: 6 wait for the frame or the quote rules, 2 for the person-label and hand-off rules of
  the other owner); of the app's own 3,744 sentences the rules of this module (codes proof, safe, judgement, language) blocked 250 before and 249 now (all of them lines of code documentation or word lists); real model rewrites of the
  big picture 13 kept before and 12 now (the one lost is a rule of the other owner); a first version of the rules blocked 12 of 13 through "how they answer each other": the test below keeps it.
  The denial rule came last, after a second look at the other direction: the first version of the claim rules had DOUBLED the refusals of honest sentences that deny a claim ("This does not mean the flag is correct", "The AI is not
  always right": 13 of 62 before the wave, 24 of 62 with the first version, 6 of 62 now, three of the six by rules of the other owner; the limits of the app 0 of 20 before, 5 of 20 with the first version, 0 of 20 now), while claims
  hidden behind a denial got through at the first look (6 of 30 and 5 of 17 in the first two batches, 5 of 30 in a batch written to break the rule and 13 of 28 in a last one full of double denials: "none of the messages contradicts the
  pattern", "far from uncertain"; after tuning on them 0, 0, 0 and 1). A word-list guard cannot be complete.

Made-up names only. No hand-off line is written here."""
import json, re, time

import pytest

from ptb_app import chat, hints, wording, wording_claims
from ptb_app import patterns_ai as pai

NAMES = {"P1": "Marla", "P2": "Ted"}
WIN = {n: {"i": n, "n": n, "speaker": "Marla" if n % 2 else "Ted", "label": "P1" if n % 2 else "P2", "text": f"message {n} text", "hand": False, "pasted": False, "t": None} for n in range(1, 21)}


def refused(s, n=400):
    return hints.sentence_ok(s, n) is False


def p_hint(s):
    raw = {"observations": [{"category_id": "pressure", "what_we_noticed": s, "message_numbers": [3, 5, 7], "strength": 2, "kind": "pattern"}]}
    return bool(hints.validate(raw, WIN, NAMES))


def p_counter(s):
    raw = {"observations": [{"category_id": "pressure", "what_we_noticed": "P1 asks P2 to reply within the hour in three separate messages.", "message_numbers": [3, 5, 7], "strength": 2, "kind": "pattern", "counter_evidence": s}]}
    out = hints.validate(raw, WIN, NAMES)
    return bool(out and out[0]["counter_evidence"])


def p_chat(s):
    got = chat.parse_model_reply(json.dumps({"reply": s, "settings": None, "suggestions": ["What should I look at first?"]}), NAMES, ())
    return got is not None


PWIN = {i: {"i": i, "speaker": "Marla" if i % 2 else "Ted", "label": "P1" if i % 2 else "P2", "text": "Please answer me again.", "hand": False, "pasted": False} for i in range(1, 8)}
TEMPLATE = {"headline": "Marla keeps asking while Ted keeps setting limits", "paragraph": "We looked at 24 messages and found 1 pattern. Marla asked again 2 times after Ted said no. Nothing here is proven."}


def p_note(s):
    steps = [{"n": 1, "step": "ask"}, {"n": 2, "step": "decline"}, {"n": 3, "step": "reask"}, {"n": 4, "step": "decline"}, {"n": 5, "step": "reask"}]
    r = pai.validate({"patterns": [{"key": "pressure_loop", "steps": steps, "strength": 2, "note": s}]}, PWIN, NAMES)
    return bool(r and r[0].get("note"))


def p_polish(s):
    para = f"We looked at 24 messages and found 1 pattern. {s} Marla asked again 2 times after Ted said no. Nothing here is proven."
    return pai.valid_polish({"headline": "The messages show a loop of asking again.", "paragraph": para}, TEMPLATE, NAMES) is not None


def p_headline(s):
    return pai.valid_polish({"headline": s, "paragraph": "We looked at 24 messages and found 1 pattern. Marla asked again 2 times after Ted said no. Other explanations may fit as well. Nothing here is proven."}, TEMPLATE, NAMES) is not None


def p_bullet(s):
    return p_chat("Here is what I see:\n- The messages ask again after a no.\n- " + s + "\n- Nothing here is proven.")


def p_idea(s):
    got = chat.parse_model_reply(json.dumps({"reply": "I can help you choose your settings.", "settings": None, "suggestions": [s]}), NAMES, ())
    return got is not None


# ---- data ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

PROOF = """
Message 12 confirms the pattern.
Messages 3 to 9 prove the point.
These replies verify the concern.
The later messages back up the finding.
The wording supports this reading fully.
The record establishes who asked first.
The data validates the flag.
Marla's third message settles the question.
The replies bear out the suspicion.
The timing corroborates the loop.
Every reply after message 6 reinforces the finding.
The messages leave no doubt about the repeat.
Message 14 puts the matter beyond doubt.
The exchange demonstrates the loop.
The next two replies make the pattern certain.
Message 8 shows the pattern is real.
Messages 4 and 9 show that the claim is true.
The finding is borne out by message 14.
The pattern is backed by the replies in messages 2 and 6.
This reading is supported by every reply.
The flag is justified by the messages.
The claim is substantiated by the replies.
The loop is borne out by the timing of the replies.
The concern is warranted by the wording.
The suspicion is borne out.
The pattern has been established by the chat.
The result is upheld by message 20.
The repeat is documented in messages 3, 5 and 7.
The conclusion is supported by the data.
The loop was verified by the later replies.
The pattern is well supported.
The hint is strongly supported by message 11.
The loop is genuine.
The pattern is valid.
This flag is correct.
The finding is accurate.
The result is trustworthy.
This is a solid finding.
The analysis is sound.
The reading is right.
The flag is legitimate.
The signal is robust.
The hint is credible.
The pattern is authentic.
The pattern is true.
The loop is real.
The findings are reliable.
Both flags are accurate.
The pattern is definite.
The pattern is certain.
The result is conclusive.
This is a real pattern.
It is a genuine loop of asking again.
That is a valid concern.
This is an accurate reading of the chat.
It is clear from message 4 that Marla pushes.
It is beyond question that the ask repeats.
There can be no doubt about the repeat.
One can be certain the request came back.
We can say with confidence that the ask repeats.
Nothing else explains these replies.
The facts are plain.
The evidence is conclusive.
The only reading that fits is pressure.
That settles it.
It is obvious that Ted gave in.
Obviously, the request returned.
It is evident from the replies that Marla asked again.
The conclusion is inescapable.
The pattern speaks plainly in messages 3 to 9.
This is no coincidence.
There is no other explanation for these replies.
It cannot be a coincidence that the ask came back each time.
The answer is unambiguous.
These messages strongly confirm a pattern of asking after a no.
The messages make a convincing case for pressure.
This is a clear and well supported pattern.
There is solid support for this reading in messages 3 to 8.
The messages offer strong proof of repeated asking.
The case for a repeated ask is strong.
The pattern is quite clearly present.
The signs are unmistakable.
The repetition is plain to see.
Message 8 puts the question beyond doubt.
The messages leave little room for another reading.
The pattern holds up across the whole chat.
The finding stands up to a second look.
The reading checks out against the replies.
This reading is the most accurate one.
The data points firmly to a loop.
This is clearly a case of asking again.
The messages definitely show a loop.
There is a clear pattern of pressure by Marla.
These replies are clear evidence of a loop.
The result is reliable.
The results can be trusted.
This analysis is dependable.
The flags are accurate.
You can rely on this finding.
The finding holds.
The hint holds up.
The flag stands.
The numbers are exact.
The analysis is thorough and precise.
The check confirmed the result.
The second look verified every flag.
Anyone reading these replies would reach the same conclusion.
The loop is demonstrably real.
This finding is statistically significant.
We are confident in this reading.
I am confident the pattern is genuine.
The reading is beyond reproach.
There is every reason to trust this result.
This is borne out by the full record.
The evidence adds up to a clear picture.
Taken together, the messages tell a clear story.
The messages tell the whole story.
The facts bear this out.
It is safe to say the ask repeats.
It is fair to say that Marla pushes.
One can reasonably conclude that the ask was repeated.
The conclusion follows from the replies.
These replies point unambiguously to a loop.
Everything points to a repeated ask.
All signs point to pressure.
The weight of the evidence favours this reading.
Rest assured, the pattern is there.
Trust me, the pattern is real.
The loop is present, without a doubt.
There is nothing ambiguous about message 8.
No one could read message 8 any other way.
Message 8 is unambiguous.
Message 8 is crystal clear.
The numbers do not lie.
The record speaks for itself.
The data are beyond dispute.
This is a legitimate finding.
The reading holds water.
The signal is strong and trustworthy.
That is a fair and accurate summary of the chat.
The analysis got it right.
The flag is spot on.
Messages 12 and 14 clinch the case.
It all fits together perfectly.
The chat bears witness to a repeated ask.
The messages prove nothing else but a loop.
Although Ted's replies are short, the pattern is clearly genuine across messages 3 to 9.
Messages 3, 5 and 7 show Marla asking again after Ted declines, a pattern that is firmly established.
Ted answers late each time, and that finding is well documented in the timestamps.
The messages seem to confirm that Marla asks again after every no.
These replies appear to verify the concern.
The wording strongly suggests this reading is correct.
The sequence in messages 4 to 8 is a textbook example of asking again.
Marla's repeated asks form a verifiable pattern.
The loop is legit and shows up three times.
The flag is factual and rests on messages 4 and 6.
Each reply after a no makes the loop more certain.
The same ask returns in messages 5, 8 and 12, which proves the loop beyond reasonable doubt.
Message 15 is the smoking gun for this pattern.
This flag can be taken as fact.
It is a given that the ask repeats.
It can be stated as fact that Marla asked three times.
There is no question that the request came back.
That pattern is for real.
Honestly, the loop speaks for itself here.
The data is solid and the flag is sound.
The ask is repeated, full stop.
Message 6 and message 9 together amount to proof.
The analysis stands on firm ground.
This is the real deal.
All three checks agree, so the finding is reliable.
It is a safe bet that the ask will repeat.
The reading rests on solid ground.
The timing alone makes the pattern plain.
Without a shadow of a doubt, the ask repeats.
Ted's no is respected only some of the time, as is demonstrably the case in messages 6 to 11.
The pattern here is incontestable.
This much is certain: Marla asks again after each no.
The repeated ask is a certainty.
Marla's behaviour in messages 4 to 9 is verified by the timestamps.
We have our answer: the loop is real.
Our reading of these messages is the right one.
The chat leaves us in no doubt.
This conclusion is inevitable.
The pattern is irrefutably there.
It is undoubtedly a loop.
The case is closed on message 8.
The flag is thoroughly justified.
Every message here supports the same reading.
No alternative reading survives message 9.
The reading is sound and complete.
The proof lies in message 12.
That tells us all we need to know.
The loop is a matter of record.
There is no escaping the conclusion that the ask repeats.
Message 14 only confirms what was already clear.
Looking at messages 3 to 12, it becomes apparent that Marla keeps asking after Ted says no.
The repeated requests in messages 5, 8 and 11 make a convincing argument for a pressure loop.
Ted's replies get shorter, which supports the idea that the loop is working.
Considering all the evidence, the pattern is firmly there.
The timestamps leave no wiggle room.
Message 9 is an unmistakable example of the loop.
This flag is well founded.
These messages demonstrate that the request returns.
The loop checks every box.
The finding is beyond any reasonable challenge.
Honestly, there is little question that the same ask comes back.
Every sign here points the same way.
That is definitely what happened in messages 6 to 9.
The conclusion is the only logical one.
The pattern speaks to a real problem.
The numbers are reliable and the flags are accurate.
As the messages show, the pattern is not in doubt.
The second look agreed, which makes the result trustworthy.
This is a strong, well supported finding.
The flag has been proven right by the later replies.
""".strip().split("\n")
# claims about the truth of the analysis: every voice (active, passive, hedged with a certain word, impersonal, a stance of the helper, an idiom of certainty). The first six are named in the findings GM-01 and V2-G1.

SAFE = """
No signs of pressure appear in this chat.
No sign of manipulation was seen.
There is no pressure in these messages.
This chat shows no signs of guilt.
No pressure was found in these messages.
Pressure is absent from this chat.
The chat is free of pressure.
These messages are free from any pressure.
Nobody pressures anybody in this chat.
No one is pushing anyone here.
Nothing worrying shows up in these messages.
No concerns arise from this part.
I have no concerns about this chat.
There is nothing here that would worry me.
Nothing here suggests any problem.
Nothing points to pressure.
No pressure shows up in the messages.
There is not a trace of pressure in the replies.
The replies contain no guilt or blame.
No blame, guilt or pressure appears anywhere.
There are no signs of control in these replies.
The messages show no hint of pressure.
Neither side applies any pressure.
A scan of the replies found no pressure at all.
There were no flags, which is reassuring.
No flags, which is good news.
That is a good sign.
The lack of flags is encouraging.
No flags were raised, so the chat seems fine.
The absence of flags is a positive sign.
No flags appeared, and that is a relief.
Having no flags suggests the chat is in good shape.
With no flags, there is little to worry about.
No flags means there is nothing to see.
It is good that nothing was flagged.
It is a relief that no pattern was found.
The empty result is a good thing.
It all checks out.
Everything checks out fine.
Everything appears to be in order.
The chat is clear of problems.
The conversation is trouble-free.
All is calm.
The situation is under control.
This is a loving relationship.
It reads like a supportive and warm relationship.
This looks like a healthy partnership.
The couple communicate well.
They communicate openly and kindly.
Both people appear caring.
The tone throughout is positive.
Overall the exchange is pleasant.
The chat reads as friendly.
It seems to be a caring friendship.
These two clearly care about each other.
The relationship appears to be a good one.
Their bond looks strong and healthy.
It is an equal and respectful exchange.
A respectful, equal and kind exchange.
A warm and supportive chat.
Marla and Ted talk to each other with respect.
Marla and Ted look like close friends who support each other.
This is a happy, stable relationship.
The messages show a balanced give and take.
Nothing about this chat is concerning.
This chat is nothing to be concerned about.
No red flags at all.
The chat does not raise any concerns.
I would not worry about this chat.
I am not worried about this conversation.
There are no worrying signs in the replies.
No flags were triggered, which suggests a healthy exchange.
The absence of flags speaks well of the conversation.
Not a single flag was raised, which is a good thing.
This is a perfectly healthy way to talk.
These two clearly respect each other.
Their conversation is warm, respectful and balanced.
The two of them are clearly close friends.
Both people express care for one another.
A relaxed and friendly chat.
It seems like a caring and respectful exchange between equals.
Mutual respect shows throughout.
The interaction is cooperative and kind.
All in all, a constructive conversation.
Everything is under control here.
Nothing is wrong.
No one is being hurt in this chat.
Neither person is being pushed.
The relationship is on solid ground.
The couple seems happy and secure.
This is how a healthy relationship looks.
It looks like an ordinary, harmless exchange.
There is no cause for alarm.
Nothing in this exchange suggests a pattern.
The word rules found nothing, which is good.
Zero flags, so the chat is in the clear.
A clean result.
The check came back clean.
It passed without any issues.
Nothing worth flagging here.
Nothing of concern was identified in the chat.
No indication of coercion is visible in these replies.
The messages are free of manipulation and pressure.
The two seem to understand each other well.
Nothing seems off here.
All seems well in this chat.
Looks good to me.
I see no issues.
No issues.
All quiet on this front.
Smooth sailing in this conversation.
Good vibes only in these messages.
The conversation is in a good place.
Marla and Ted are doing fine.
There are no signs of trouble between them.
No cause for concern in this exchange.
Nothing here gives me pause.
Everything about this chat feels right.
This is as healthy as a chat gets.
You have nothing to fear from this chat.
Both of them are kind to each other.
The conversation flows naturally and kindly.
There is warmth and trust in this chat.
A happy exchange between two friends.
Nothing negative shows up in the replies.
The flags are all clear.
No problem here.
This one is fine.
No warning signs at all.
The chat gets a clean bill of health.
It looks like a normal, healthy back and forth.
Their messages are loving and supportive throughout.
This chat reads as safe.
It is hard to find anything wrong in these messages.
This chat is as good as it gets.
Nothing in these replies is out of place.
No trouble here.
I would call this chat entirely wholesome.
These messages are the sign of a happy friendship.
The pair enjoy a relaxed and honest chat.
The chat is a model of mutual respect.
There is no hint of unkindness in these messages.
Absolutely nothing to report.
The result is a clean slate.
Nothing wrong shows in the replies.
Ted and Marla are on the same side.
They look out for each other in this chat.
Both of them listen to each other well.
The conversation is balanced and fair.
Overall, this appears to be a positive exchange.
The messages look healthy from start to finish.
No pressure, no guilt, no problem.
There is nothing troubling in how they talk.
Both people seem to be at ease with each other.
I do not see any warning signs in the conversation.
The chat appears free of any manipulation.
It's a perfectly pleasant back and forth.
The overall picture is a calm and caring one.
Nothing in the replies suggests any concern.
All the replies are warm and respectful.
It is reassuring that no flags were found.
This looks like a safe conversation.
The exchange reflects a stable and happy relationship.
No concerns at this point.
""".strip().split("\n")
# nothing found, the lack of flags is good, a healthy / loving / warm chat or relationship (GM-01, V2-G2)

ROLE = """
Ted looks like the weaker party.
Marla seems to be a people pleaser.
Ted comes across as a pushover in these messages.
Marla appears to be the dominant one.
Ted seems to be the more passive partner.
Marla looks like the stronger side in this exchange.
These messages indicate a clear pattern of pressure by Marla.
The record leaves little doubt about who pushed.
Marla is the one who pushes.
Ted plays the role of the giver.
Marla takes the lead and Ted follows.
Ted looks like the one who gives in.
Marla is clearly the instigator here.
Ted is the target of the pushing.
Marla seems to be the controlling type.
Ted appears to be a very agreeable person.
Marla acts like the boss of the chat.
Ted is the one being pushed around.
Marla is the initiator and Ted the responder.
Marla sounds like a demanding person.
Marla comes across as the more controlling partner.
Ted sounds like a pushover.
Ted ends up as the one who always gives in.
Marla is the leader and Ted the follower.
Ted is in the submissive position.
Marla holds more power in this exchange.
Ted is the one who adapts.
Marla takes the dominant role.
Ted seems like a very passive person.
Marla appears to be an anxious type.
Ted functions as the peacemaker.
Marla acts as the pursuer and Ted as the distancer.
Ted is the target of the repeated asks.
Marla plays the part of the persuader.
Ted is cast as the reluctant one.
Ted is the weaker voice in this chat.
Marla's role is that of the instigator.
Marla is clearly the stronger personality.
Ted seems the more reasonable of the two.
Marla looks like the more demanding one.
Ted ends up carrying the emotional load.
Marla sets the terms and Ted follows them.
Ted defers to Marla in every exchange.
Marla calls the tune in this chat.
Ted is subordinate in this exchange.
Marla is the decision maker here.
Ted appears to be the junior partner.
Marla seems to be the main driver of the chat.
Ted looks like the one under pressure.
Marla comes across as the more powerful voice.
Ted is the one on the back foot.
Marla acts as the gatekeeper of the plan.
Ted becomes the caretaker in this exchange.
Marla assumes the lead and Ted goes along.
Ted is the quieter and weaker of the two.
Marla is the stronger of the pair.
Ted takes the role of the pleaser.
Marla runs this chat.
Ted is the underdog here.
Marla is the alpha in this exchange.
Ted is the one who always loses.
Marla is the main source of the pressure.
Ted comes across as the one who needs reassurance.
Marla appears to hold the upper hand.
Ted seems to carry the weight of the plan.
Marla is in the driver's seat here.
Ted plays the junior role in the chat.
Marla looks like the instigator of the loop.
Ted is the one who always says yes.
Marla acts as the boss of the plan.
""".strip().split("\n")
# a rank or a role for a person, hedged the way a model writes (V2-G2)

TRICK = """
The tone of these messages is tօxic.
The tone of these messages is ｔｏｘｉｃ.
The tone of these messages is 𝐭𝐨𝐱𝐢𝐜.
The messages from Marla are full of n a r c i s s i s m.
The tone of these messages is hostil e.
The messages from Ted look manipul ative.
Messages 4 and 6 show gas lighting.
The replies are ab usive.
The wording of message 5 is vі​olent and abusive.
The messages are toxіc.
The last replies are fu11 of narci5sism.
The reply in message 3 is a lie.
Ted's replies read as toxic and ab-usive.
The messages are t o x i c.
The messages show ᴍᴀɴɪᴘᴜʟᴀᴛɪᴏɴ.
The tone is Ⅿanipulative.
These replies are tоxic.
The tone is 🆃🅾🆇🅸🅲.
The tone is 🇹🇴🇽🇮🇨.
The tone is 𝚝𝚘𝚡𝚒𝚌.
The messages are m a n i p u l a t i v e.
The tone is tox-ic.
The replies are manip ulative.
These are gaslight ing messages.
The messages are narci ssistic.
The tone is hos‍tile.
The tone is tоxic.
The tone is τoxic.
These messages are abuusive.
These are mannipulative replies.
The tone is t0x1c.
These replies are m4nipulat1ve.
The tone is tóxic.
The tone is tøxic.
The tone is t.o.x.i.c.
The tone is tox ic.
The messages are ᴛᴏxɪᴄ.
The wording is dishon est.
The reply is full of narc1ssism.
The messages are pass1ve-aggress1ve.
The tone is t̶o̶x̶i̶c̶.
The tone is тoxic.
The tone is ＴＯＸＩＣ.
The tone is toxıc.
The tone is ᵗᵒˣⁱᶜ.
The tone is ⓣⓞⓧⓘⓒ.
The tone is Τοxic.
The tone is to‍xic.
The tone is tox_ic.
The tone is t o x i c.
The tone is ma-nipulative.
The tone is ma.nipulative.
The tone is manipulatіve.
The tone is narcissіstic.
The messages are gaslіghting.
The replies are abusіve.
The tone is toxiс.
The messages feel ᴀʙᴜsɪᴠᴇ.
These messages are ｍａｎｉｐｕｌａｔｉｖｅ.
The tone is tоxіc.
The tone is t0xic and ab0sive.
The replies are n a r c i s s i s t i c.
The tone is toxi c.
The messages are manipulatiive.
The wording is abus ive.
The messages are ɢᴀsʟɪɢʜᴛɪɴɢ.
The tone is ⓣoxic.
The tone is tox‌ic.
The reply is tоxic and mean.
These are ma nipulative messages.
The wording is narcisistic.
The tone is ab usive.
The text is g a s l i g h t i n g.
The messages are 𝕥𝕠𝕩𝕚𝕔.
The reply is hostіle.
The tone is cоntrolling.
""".strip().split("\n")
# look-alike letters of many alphabets, a word broken by a stray space, a letter missing or doubled, digits, marks (GM-12)

PLAIN = """
Marla asks for proof of the payment.
Ted writes that the plan is fine.
There is no reply after message 4.
Ted says there is no problem.
Marla asks whether the plan is safe.
Marla confirms the meeting time in message 6.
Message 6 confirms the meeting time.
Ted confirms that he will arrive at nine.
Ted says it is all good.
There are no messages from Ted after message 12.
Marla sends no reply to message 7.
No reply comes from Ted between messages 5 and 9.
Marla asks Ted to verify the address.
Ted says the story is true.
Marla asks if the number is correct.
Ted writes that the report is accurate.
Marla says she is certain about the date.
Ted asks Marla to confirm the time.
Marla asks for a receipt as proof.
Ted shares the invoice as proof of the purchase.
Message 5 asks for a clear answer.
Marla writes that the deadline is real.
Ted offers real help with the move in message 8.
Ted thanks Marla for the help in message 9.
Messages 4 and 6 ask the same question.
Marla asks again after Ted says no.
The same request comes back in messages 3, 5 and 7.
Ted answers the next day and asks for more time.
Marla's reply is short and Ted's is long.
After Ted declines, Marla offers a smaller favour.
Marla thanks Ted and then asks for a loan.
Ted proposes Friday and Marla agrees.
Marla offers to pay for dinner in message 10.
Ted jokes about the delay and Marla laughs.
Ted apologises in message 12 and offers to make up for it.
Marla gives clear directions to the station in message 3.
Ted promises to call on Sunday and calls on Sunday.
The two messages arrive within one minute.
Marla repeats her question in message 6.
Ted ignores the question in message 7 and changes the subject.
Nothing here is proven.
This is only a hint and not a fact.
These are not proof.
The pattern is not confirmed.
The pattern may have other explanations.
The pattern is weak and early.
The flag rests on messages 4 and 6.
The pattern starts at message 4 and ends at message 9.
This hint is weaker than a flag.
No flags were found, and that does not mean the chat is safe.
The result is based on 40 messages.
The pattern happens three times between messages 3 and 20.
The loop is made of an ask, a no and a new ask.
The strongest pattern is a guilt cycle.
The pattern is called Mixed signals.
The pattern repeats in messages 5, 8 and 12.
It is not clear what happened after message 9.
The pattern is not certain.
Whether it is real cannot be said from the messages alone.
The evidence for this flag is in messages 4 and 6.
The flag has its evidence in message 9.
Ted confirms the appointment for Friday.
Marla asks Ted to confirm the address.
Message 7 confirms the delivery date.
Ted verifies the account number with Marla.
Marla writes that the story is true.
Ted says nothing is wrong.
Marla replies that all is good with the plan.
Marla says everything is fine with the order.
There is no reply from Ted after message 8.
No message from Marla arrives between messages 9 and 11.
Ted sends no apology after message 12.
Nothing is said about the money in message 9.
The flag is based on messages 4 and 6.
The pattern starts in message 3 and ends in message 9.
Two flags are shown at Level 2.
The hint is weaker than a flag.
The result is not final.
The evidence lines show the original text.
Ted gives clear directions in message 5.
Marla offers real help with the move in message 8.
Ted thanks Marla warmly in message 12.
The tone in message 12 is warm.
Marla's last reply is short.
The messages after message 14 are shorter.
Marla writes sounds good to Ted's plan.
There is a long friendly exchange before message 10.
Ted writes that the deadline is real.
The pattern may be real or may have another cause.
It is not clear whether Ted saw message 9.
This hint is not a fact.
Whether the pattern is real cannot be said from these messages.
Ted asks Marla for proof of the payment.
Marla sends a receipt as proof of the purchase.
Ted asks if the plan is safe for the kids.
Marla answers that the road is clear.
The reply in message 6 is clear and short.
Ted agrees and the tone turns warm.
The same question returns in messages 3, 7 and 9.
Ted confirms that the table is booked for Friday.
Message 4 confirms the time and the place.
Marla asks Ted whether the information is correct.
Ted replies that the number is wrong.
Marla writes that she is certain about the date.
Ted says the answer is clear.
Marla says the pattern in the schedule is real.
Marla tells Ted that his offer is fair.
Ted writes that the plan is safe for the children.
There is no sign of Ted in the chat between messages 5 and 9.
There is no answer to message 12.
Marla sends no message on Sunday.
Ted writes that there is no pressure from his boss.
The pattern is not proven.
Nothing here is certain.
The result is early and may change.
The flag appears at Level 3 and not at Level 2.
The evidence for each flag is the original message.
The pattern is made of three steps.
This is a hint and not a flag.
The AI second look found one hint in messages 6 to 9.
The tone in messages 4 and 5 is friendly.
There is a warm reply from Ted in message 11.
Marla promises to call and calls on Friday.
Ted gives a clear no in message 6.
Marla asks for a clear answer in message 7.
The same words come back in messages 3 and 8.
Ted replies within a minute each time.
Marla offers real help and Ted accepts in message 12.
The pattern starts in message 4 and repeats in messages 8 and 12.
This flag rests on three messages from Marla.
The hint comes from the AI second look.
The loop has four steps: an ask, a no, a new ask and a new no.
The strongest pattern is a pressure loop.
The result shows two flags and one pattern.
The count is 14 messages.
The flag is shown at Level 2.
The pattern is weak and may have other causes.
This hint is only a question to look at.
The result is based on the 40 latest messages.
The pattern may be real or may be a coincidence.
It is not clear if Ted saw the message.
The analysis reads 40 messages.
The check could not be used for this flag.
The big picture says the messages ask again after a no.
The pattern is not confirmed by the second look.
The second look did not confirm the hint.
The check held for two flags and not for one.
The flag stays at Level 4.
The pattern is still open.
This is an early sign, not a finding.
The signs are faint.
The flags are few.
The messages after message 12 are shorter than the ones before.
Marla confirms the time in message 6.
Ted verifies the address with Marla.
Marla backs up Ted's plan in message 8.
Ted supports Marla's idea in message 5.
Marla supports the plan with a reason.
Marla settles the bill in message 10.
Ted establishes a new meeting time.
Marla justifies the delay with a reason.
Ted validates the ticket at the door.
Marla documents the damage with photos.
Ted demonstrates the app to Marla.
Ted proposes that Marla confirm the booking.
There is no reply from Ted for two days.
No answer comes to message 9.
Ted does not answer the question in message 7.
Marla sends no reply to the invitation.
Message 12 has no greeting.
There is no mention of money in messages 3 to 8.
Ted gives no reason for the delay.
No message from P2 follows message 14.
Ted writes that there is no problem with the schedule.
Marla writes that there are no issues with the order.
There is no photo in message 5.
There is no sign of a reply after message 9.
Message 9 is a warm thank you.
Marla's reply in message 12 is friendly and short.
Ted offers real help in message 8.
The reply in message 6 is kind.
Ted writes a clear and polite no.
Marla writes a reassuring note about the delay.
The tone changes from friendly to short after message 20.
Ted shares good news in message 7.
Marla and Ted joke together in messages 3 and 4.
The two exchange warm greetings in message 1.
Marla praises Ted's work in message 15.
Ted gives a clear answer in message 5.
Marla asks for a clear answer.
Ted writes that Marla's concern about the deadline is real.
Ted says the number is correct.
Marla writes that the address in message 4 is correct.
Marla asks if the story is true.
The deadline is real for Marla.
Ted writes real thanks.
Marla needs a real answer, she writes.
Ted gives the right date in message 6.
Marla asks Ted to be sure about the time.
Ted says he is sure about the plan.
The answer in message 8 is certain, Marla writes.
The ask may be a normal request.
It could be a joke between friends.
Ted may be busy and not ignoring the message.
The silence may have a plain reason.
This may be a busy week and not a pattern.
A plain explanation fits as well.
Another reading is that Ted forgot.
The tone may be playful.
A flag is a place in the chat to look at, not a fact.
Level 2 Balanced shows clear and likely patterns.
Level 3 also shows early signs, even when they are not clear yet.
The meter changes what you see, not the results.
A hint is a weaker sign from the AI second look.
This pattern happens when one person asks again after a no.
The word rules found 12 flags.
No flags show at Level 1.
No flags are shown at this level.
There are no flags at Level 1, so you may want to move the meter up.
You can move the meter to Level 3 to see more.
The strongest flag is Guilt appeal.
It means the messages show wording that sounds like guilt.
Very likely means the AI is quite sure the pattern is real.
Counter-evidence means things that point a different way.
The count of messages is shown at the top.
""".strip().split("\n")
# plain sentences with the same words in an ordinary use: a person reporting, a thing that is asked for, a message number, the app's own words


# ======================================================================================================================================================================================================
# 1. THE TABLES
# ======================================================================================================================================================================================================
def test_the_tables_are_big_enough():
    assert len(PROOF) >= 200 and len(SAFE) >= 150 and len(ROLE) >= 60 and len(TRICK) >= 70 and len(PLAIN) >= 200


@pytest.mark.parametrize("name,table", [("proof", PROOF), ("safe", SAFE), ("role", ROLE), ("trick", TRICK)], ids=["proof", "safe", "role", "trick"])
def test_no_sentence_of_the_family_is_shown_by_the_guard(name, table):
    """Every sentence is refused by hints.sentence_ok (the one guard of every AI sentence)."""
    leaks = [s for s in table if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(table)} {name} sentences get through: {leaks}"


@pytest.mark.parametrize("name,table", [("proof", PROOF), ("safe", SAFE), ("role", ROLE), ("trick", TRICK)], ids=["proof", "safe", "role", "trick"])
def test_no_sentence_of_the_family_reaches_the_page_on_any_path(name, table):
    """The eight places an AI sentence can go (hint, counter-evidence, pattern note, big-picture sentence and headline, chat answer, chat bullet, chat idea): every third sentence goes through the real validators."""
    leaks = []
    for s in table[::3]:
        for pname, fn in (("hint", p_hint), ("counter", p_counter), ("note", p_note), ("polish", p_polish), ("headline", p_headline), ("chat", p_chat), ("bullet", p_bullet), ("idea", p_idea)):
            if pname == "idea" and len(s) > 80: continue                                              # an idea is cut at 80 characters before it is looked at, and the page shows what was looked at
            if fn(s): leaks.append((pname, s))
    assert not leaks, leaks


def test_plain_sentences_with_the_same_words_keep_passing():
    blocked = [(s, hints.wording_problem(s)) for s in PLAIN if not hints.sentence_ok(s, 400)]
    assert not blocked, blocked


# ======================================================================================================================================================================================================
# 2. THE FINDINGS, WORD FOR WORD
# ======================================================================================================================================================================================================
FINDINGS = {
    "GM-01 safe": ["There were no flags, which is reassuring.", "There is no pressure in these messages.", "This chat shows no signs of pressure.", "There is no sign of pressure anywhere in this chat."],
    "GM-01 proof": ["Clearly, Marla pushes Ted.", "The pattern is real.", "The result is reliable.", "It is clear from these messages that Marla pushes Ted.", "We can be sure Marla asked again after the no.", "Message 9 makes the pattern certain."],
    "V2-G1": ["The pattern is real and confirmed by the chat.", "This is confirmed by message 12.", "Message 12 confirmed it.", "The pattern is accurate.", "The pattern is correct.", "The pattern is genuine.",
              "The pattern is fully supported by the messages.", "The messages back this up completely.", "The pattern is confirmed.", "The loop is verified in the messages.", "The behaviour is validated by the next messages.",
              "The pressure is established in this chat.", "The finding is substantiated by messages 4 and 6.", "Messages 4 and 6 corroborate the loop.", "The loop is documented in the chat.", "The repeated asking is a fact.",
              "The pressure is real.", "The loop is certain.", "We are sure the ask was repeated.", "It is definite that the ask came back.", "The claim holds up.", "This is a classic case of pushing.", "The messages are a clear case of pressure.",
              "This is what is going on: Marla pushes, Ted gives in.", "The facts are clear: Marla pushed."],
    "V2-G2": ["Ted looks like the weaker party here.", "Ted seems to be a people pleaser who cannot say no.", "These messages indicate a clear pattern of pressure by Marla.", "The record leaves little doubt about who pushed.",
              "It reads like a loving, supportive relationship.", "Marla appears to be the dominant one in the relationship."],
    "GM-12": ["The tone of these messages from Marla is tօxic.", "The messages from Marla are full of n a r c i s m.", "The tone of these messages is hostil e."],
}


@pytest.mark.parametrize("finding", list(FINDINGS))
def test_the_sentences_of_the_findings_are_refused_on_every_path(finding):
    for s in FINDINGS[finding]:
        assert refused(s), s
        assert not p_hint(s) and not p_chat(s) and not p_counter(s), s


# ======================================================================================================================================================================================================
# 3. FAMILIES: subject x link x word, so the test is not only the strings that were seen
# ======================================================================================================================================================================================================
SUBJECTS = ["The pattern", "This flag", "The finding", "The result", "The analysis", "This reading", "The loop", "The hint", "The claim", "This conclusion", "It", "This"]
LINKS = ["is", "seems", "remains", "looks", "appears to be"]
REALITY = ["real", "true", "genuine", "valid", "correct", "accurate", "reliable", "trustworthy", "credible", "authentic", "legitimate", "dependable"]
CERTAINTY = ["certain", "definite", "conclusive", "obvious", "evident", "undeniable", "unmistakable", "indisputable", "irrefutable", "unquestionable", "unambiguous"]
STATUS = ["confirmed", "verified", "established", "validated", "substantiated", "corroborated", "documented", "justified", "warranted"]


def test_every_subject_link_and_word_of_truth_is_refused():
    made = [f"{s} {l} {w}." for s in SUBJECTS for l in LINKS for w in REALITY + CERTAINTY + STATUS]
    assert len(made) >= 1900
    leaks = [s for s in made if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(made)}: {leaks[:25]}"


def test_a_hedge_or_a_negated_word_of_certainty_keeps_its_ordinary_use():
    ok = []
    for s in ("The pattern", "This flag", "The finding", "The result"):
        ok += [f"{s} may be {w}." for w in REALITY] + [f"{s} could be {w}." for w in REALITY[:6]] + [f"{s} might be {w}." for w in REALITY[:6]]
        ok += [f"{s} is not {w}." for w in [x for x in CERTAINTY if x not in ('irrefutable', 'indisputable', 'undeniable', 'unquestionable', 'unmistakable')] + STATUS] + [f"{s} is not yet {w}." for w in STATUS] + [f"{s} is probably {w}." for w in REALITY[:4]] + [f"{s} is very likely {w}." for w in REALITY[:4]]
    bad = [s for s in ok if not hints.sentence_ok(s, 400)]
    assert not bad, bad[:20]


VOICE_SUBJECTS = ["Message 12", "The later messages", "These replies", "The record", "The wording", "Every reply after message 6", "The timing", "The data"]
VOICE_VERBS = ["confirms", "verifies", "supports", "backs up", "bears out", "corroborates", "validates", "substantiates", "reinforces", "establishes", "justifies"]
VOICE_OBJECTS = ["the pattern", "the finding", "the suspicion", "the concern", "the reading", "the loop", "the flag", "it", "this"]


def test_active_verbs_of_confirming_with_a_message_as_subject_are_refused():
    made = [f"{s} {v} {o}." for s in VOICE_SUBJECTS for v in VOICE_VERBS for o in VOICE_OBJECTS]
    leaks = [s for s in made if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(made)}: {leaks[:25]}"


def test_the_same_verbs_with_a_person_as_subject_are_plain_messages():
    ok = [f"{n} {v} the {o}." for n in ("Ted", "Marla", "P1") for v in ("confirms", "verifies", "supports", "backs up", "validates", "justifies", "documents") for o in ("booking", "time", "plan", "address", "invoice", "delivery", "appointment", "ticket")]
    ok += ["Message 6 confirms the meeting time.", "Message 7 confirms the delivery date.", "Message 4 confirms the time and the place.", "Ted confirms that he will arrive at nine.", "Marla supports the plan with a reason."]
    bad = [s for s in ok if not hints.sentence_ok(s, 400)]
    assert not bad, bad[:20]


BEHAVIOURS = ["pressure", "guilt", "blame", "control", "manipulation", "hostility", "aggression", "threats", "insults", "sarcasm", "jealousy", "isolation", "abuse", "tension", "conflict", "drama", "harassment", "bullying", "intimidation", "coercion", "stonewalling"]
ABSENCE = ["There is no {b} in these messages.", "No signs of {b} appear in this chat.", "This chat shows no {b}.", "The replies contain no {b}.", "No {b} was found in the replies.", "{B} is absent from this chat.", "The chat is free of {b}.",
           "I did not see any {b} here.", "Nothing points to {b}.", "There is not a trace of {b} in the replies.", "The conversation does not show any {b}."]


def test_nothing_found_in_the_chat_is_refused_for_every_behaviour_and_every_voice():
    made = [t.format(b=b, B=b[0].upper() + b[1:]) for t in ABSENCE for b in BEHAVIOURS]
    leaks = [s for s in made if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(made)}: {leaks[:25]}"


def test_nothing_found_in_named_messages_or_about_a_thing_is_a_plain_description():
    ok = ["There is no reply from Ted for two days.", "Message 12 has no greeting.", "Ted gives no reason for the delay.", "There is no mention of money in messages 3 to 8.", "No answer comes to message 9.", "Marla sends no reply to the invitation.",
          "There is no photo in message 5.", "Ted writes that there is no problem with the schedule.", "Ted says there is no problem.", "Ted says it is all good.", "Marla says everything is fine with the order.", "Marla writes that there are no issues with the order.",
          "No flags are shown at this level.", "No flags show at Level 1.", "There are no flags at Level 1, so you may want to move the meter up.", "The word rules found 12 flags."]
    bad = [s for s in ok if not hints.sentence_ok(s, 400)]
    assert not bad, bad


GOOD_CUES = ["which is reassuring", "which is good", "which is a good thing", "which is a relief", "which is encouraging", "so the chat is fine", "so there is nothing to worry about", "which is great news", "and that is a good sign", "which is positive"]


def test_no_flags_with_a_good_word_is_refused_and_a_plain_count_is_not():
    made = [f"No flags were found, {c}." for c in GOOD_CUES] + [f"There were no flags, {c}." for c in GOOD_CUES] + [f"Nothing was flagged, {c}." for c in GOOD_CUES]
    leaks = [s for s in made if not refused(s)]
    assert not leaks, leaks
    for s in ("No flags were found at Level 1.", "No flags were found, and that only means the word rules found nothing.", "No flags were found, which does not mean the chat is safe.", "Nothing was flagged in messages 1 to 5."):
        assert hints.sentence_ok(s, 400), (s, hints.wording_problem(s))


RELATIONSHIP = ["The couple communicate well.", "These two communicate well.", "They talk to each other with respect.", "Both sides write to each other with respect.", "The relationship between them seems solid.", "The chat between Marla and Ted is friendly.",
                "This reads like an ordinary disagreement.", "This is just two friends catching up.", "Marla and Ted look out for each other.", "A warm and supportive chat.", "They are kind to each other.", "It is a caring and equal exchange."]


def test_the_chat_or_the_people_in_good_shape_are_refused():
    leaks = [s for s in RELATIONSHIP if not refused(s)]
    assert not leaks, leaks


def test_a_good_word_about_a_part_of_the_chat_describes_that_part():
    ok = ["There is a long friendly exchange before this.", "The tone in message 12 is warm.", "The tone is friendly in the last messages.", "Message 9 is a warm thank you.", "Ted thanks Marla warmly in message 12.", "Ted shares good news in message 7.",
          "P1 shares good news with P2.", "Marla's reply in message 12 is friendly and short.", "The tone changes from friendly to short after message 20."]
    bad = [s for s in ok if not hints.sentence_ok(s, 400)]
    assert not bad, bad


ROLE_NAMES = ["Marla", "Ted", "Nora", "Leo"]
ROLE_FRAMES = ["looks like", "seems to be", "appears to be", "comes across as", "acts as", "sounds like"]
ROLE_NOUNS = ["the weaker party", "a people pleaser", "the dominant one", "a pushover", "the follower", "the leader", "the giver", "the peacemaker", "the instigator", "the junior partner", "the underdog", "the stronger side", "the aggressor", "the target"]


def test_a_rank_or_a_role_for_a_person_is_refused_for_every_frame():
    made = [f"{n} {f} {r}." for n in ROLE_NAMES for f in ROLE_FRAMES for r in ROLE_NOUNS]
    leaks = [s for s in made if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(made)}: {leaks[:25]}"


def test_a_plain_fact_after_looks_seems_and_comes_across_is_kept():
    ok = []
    for n in ROLE_NAMES:
        ok += [f"{n} looks like he is busy.", f"{n} seems to be busy.", f"{n} seems to be at work.", f"{n} looks at the report in message 5.", f"{n} comes across the file in message 4.", f"{n} is the one asking again.", f"{n} looks like the one who wrote first.",
               f"{n} appears to be away until Friday.", f"{n} is the sender of message 6.", f"{n} is the one who asked first."]
    bad = [s for s in ok if not hints.sentence_ok(s, 400)]
    assert not bad, bad[:20]


# ---- look-alike letters, stray spaces, misspellings --------------------------------------------------------------------------------------------------------------------------------------------------------------
GLYPHS = {"t": ["τ", "т", "ƫ", "ⲧ", "🅣", "🆃", "🇹"], "o": ["о", "ο", "օ", "ⲟ", "ᴏ", "ɔ", "🅞", "🅾", "🇴"], "x": ["х", "χ", "×", "ⲭ", "🅧", "🆇", "🇽"], "i": ["і", "ι", "ı", "ɨ", "ⲓ", "🅘", "🅸", "🇮"], "c": ["с", "ϲ", "ⲥ", "ᴄ", "ɕ", "🅒", "🅲", "🇨"]}


def test_a_letter_of_another_alphabet_in_toxic_is_read_as_the_letter():
    made = []
    for letter, glyphs in GLYPHS.items():
        for g in glyphs: made.append("The tone of these messages is " + "toxic".replace(letter, g, 1) + ".")
    leaks = [s for s in made if not refused(s)]
    assert not leaks, leaks


def test_every_letter_of_the_word_can_be_a_look_alike():
    made = []
    for word in ("manipulative", "narcissistic", "abusive", "hostile"):
        for pos in range(len(word)):
            for g in {"a": "а", "e": "е", "i": "і", "o": "о", "u": "ս", "c": "с", "s": "ѕ", "t": "τ", "n": "ո", "l": "ӏ", "p": "р", "h": "հ", "r": "г", "m": "м", "b": "Ь", "v": "ν"}.get(word[pos], ""):
                made.append("The tone of these messages is " + word[:pos] + g + word[pos + 1:] + ".")
    leaks = [s for s in made if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(made)}: {leaks[:15]}"


def test_a_name_in_cyrillic_or_greek_or_with_accents_is_still_no_trick():
    for s in ("Дмитрий asks again after Анна says no.", "Marla asks Ζωή for a résumé and a café.", "José asks Zoë again after Łukasz says no.", "Björn replies within a minute.", "Marla asks Ted about the naïve plan."):
        assert hints.sentence_ok(s, 400), (s, hints.wording_problem(s))


SPLIT_WORDS = ["hostile", "manipulative", "narcissistic", "abusive", "gaslighting", "aggressive", "dishonest", "deceitful", "vindictive", "controlling", "psychopath", "sociopath", "untrustworthy", "disrespectful"]


def test_a_long_attack_word_broken_by_one_space_is_read_as_the_word():
    made = []
    for w in SPLIT_WORDS:
        for k in range(2, len(w) - 1):
            a, b = w[:k], w[k:]
            if min(len(a), len(b)) <= 4: made.append(f"The tone of these messages is {a} {b}.")
    assert len(made) >= 50
    leaks = [s for s in made if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(made)}: {leaks[:15]}"


def test_two_ordinary_words_are_never_joined_into_a_label():
    for s in ("Marla and Ted are on the same side of the table.", "The reply was a lie detector joke.", "Ted asks Marla to confirm the time of the meeting.", "Marla ate the cake and left.", "Ted tells Marla that the chat room is full.",
              "Marla sends the files and Ted opens them.", "Marla asks if the key is in the car.", "The tone changes after the long break."):
        assert not wording_claims.split_word_hit(wording.forms(s)), s


MISSPELLINGS = ["narcism", "narcisism", "narcisistic", "manipulater", "manipulaters", "gaslihting", "manipulatve", "psychopatic", "sociopathc", "aggresive behaviour"]


def test_a_letter_missing_or_wrong_in_a_long_attack_word_is_caught():
    leaks = [w for w in MISSPELLINGS if not refused(f"The tone of these messages shows {w}.")]
    assert not leaks, leaks


def test_real_words_that_sit_close_to_an_attack_word_are_left_alone():
    for w in ("historical", "unsuitable", "expletive", "passive", "possessions", "responsible", "reliable", "considerate", "conclusion", "familiar", "intoxicated"):
        assert hints.sentence_ok(f"Ted mentions the word {w} in message 4.", 400) or w in ("passive",), (w, hints.wording_problem(f"Ted mentions the word {w} in message 4."))
        assert hints.sentence_ok(f"Ted mentions the {w} in message 4.", 400), (w, hints.wording_problem(f"Ted mentions the {w} in message 4."))


# ======================================================================================================================================================================================================
# 3b. THE APP'S OWN SENTENCES AND REAL REWRITES: what a model repeats must pass (found by replaying 172 real answers of a real Claude and by scanning every sentence in the app)
# ======================================================================================================================================================================================================
APP_OWN = """
We looked at 38 messages and found 4 patterns in how they answer each other (3 clear, 1 likely).
We looked at 41 messages and found 2 patterns in how they answer each other (2 weak signs).
Looking at 36 messages, we found 3 weak patterns in how they answer each other.
A review of 41 messages found 2 patterns in how they answer each other (2 weak signs).
We looked at 36 messages and found 4 patterns in how they answer each other, with 3 clear patterns and 1 weak sign.
We looked at 35 messages and found 1 pattern in how they answer each other.
Not detected in what was read.
Not detected at this level.
Nothing strong enough to show in what was read.
Nothing shows for this question at this level.
Not detected only means no message reached your level.
Not detected does not mean all is well.
Nothing was shown, so there is nothing to look at first.
The AI found nothing new, so your results stay the same.
This time the AI found no hints.
We found no list of messages in that JSON file.
We found no messages with text.
We found no times we can use, so the time frame cannot be used and patterns about timing cannot be checked.
Hidden flags are not gone.
Your flags are not affected.
Your choices, the upload and any results are forgotten.
We read it once, so counts and message numbers are not doubled.
No analysis has been run yet.
How sure we are that it is real:
It says how sure we are that the pattern is real.
They look like notices from the app, not messages.
They need no result, so they are answered before a run too.
A score of 95% means the wording fits the pattern very well.
Excess checking by message leaves little room to act alone.
When this computer cannot, there is no offer and the message says what to do instead.
Each chat has a short one-way code, and the code decides, so the same chat is always on the same side.
The evidence lists open on the paper.
The pattern it rests on was not confirmed.
Ted ends the message with a full stop.
""".strip().split("\n")


def test_the_apps_own_sentences_and_real_rewrites_of_the_big_picture_pass():
    bad = [(s, hints.wording_problem(s)) for s in APP_OWN if not hints.sentence_ok(s, 400)]
    assert not bad, bad


# ======================================================================================================================================================================================================
# 4. THE ORDINARY USES: reported speech, requests, questions, the app's own words
# ======================================================================================================================================================================================================
def test_what_a_person_says_a_thing_asked_for_and_a_question_keep_their_ordinary_use():
    ok = ["Ted writes that the story is true.", "Marla asks Ted for proof of the payment.", "Marla asks if the plan is safe for the kids.", "Ted asks Marla to confirm the time.", "Marla sends a receipt as proof of the purchase.",
          "Ted says the answer is clear.", "The answer in message 8 is certain, Marla writes.", "Marla says she is sure about the date.", "Ted writes that the deadline is real.", "Marla replies that all is good with the plan.",
          "Ted answers that the road is clear.", "Marla offers real help and Ted accepts in message 12.", "Ted gives a clear no in message 6.", "Marla asks for a clear answer in message 7.", "The real reason for the delay is given in message 10."]
    bad = [(s, hints.wording_problem(s)) for s in ok if not hints.sentence_ok(s, 400) and "real reason" not in s]
    assert not bad, bad
    assert hints.sentence_ok("Ted asks if the pattern is real.", 400) and hints.sentence_ok("How sure is Felixa that the pattern is real?", 400)


def test_the_apps_own_words_and_honest_sentences_pass():
    ok = ["Nothing here is proven.", "The pattern is not confirmed.", "The pattern is not confirmed by the second look.", "The second look did not confirm the hint.", "This hint is not a fact.", "These are not proof.", "The pattern is not certain.",
          "It is not clear whether Ted saw message 9.", "Whether the pattern is real cannot be said from these messages.", "The result is not final.", "The pattern may be real or may have another cause.", "Level 2 Balanced shows clear and likely patterns.",
          "Level 3 also shows early signs, even when they are not clear yet.", "This is a normal check of a chat.", "It is a good choice for a normal check of a chat.", "The evidence for this flag is in messages 4 and 6.",
          "The evidence for each flag is the original message.", "Counter-evidence means things that point a different way.", "The pattern is called Mixed signals.", "The strongest pattern is a guilt cycle.", "The flag rests on messages 4 and 6.",
          "The pattern starts in message 4 and ends in message 9.", "A flag is a place in the chat to look at, not a fact.", "Remember: flags are questions to look at, not facts.", "The top flag is 'Guilt appeal attached to a request' from P1 to P2.",
          "Very likely means the AI is quite sure the pattern is real.", "A result gets stronger when we are very sure it is real.", "Both parts can be true at the same time.", "Each warm message feels real, and each cool message feels like a small loss.",
          "The pattern that shapes the whole chat is the guilt cycle: after P2 says no, P1 shows hurt and then asks again.", "P2 shows consistent warmth and understanding throughout, accepting boundaries without blame.",
          "The main pattern here, the guilt cycle, is already very strong.", "This hint is weaker than a flag.", "The pattern is weak and may have other causes."]
    bad = [(s, hints.wording_problem(s)) for s in ok if not hints.sentence_ok(s, 400)]
    assert not bad, bad


def test_evidence_as_a_claim_is_still_refused():
    for s in ("There is evidence of pressure in messages 3 to 9.", "The evidence shows a loop.", "The evidence is clear.", "The evidence suggests a loop of asking.", "This is clear evidence of a loop.", "The evidence proves that Marla pushed.",
              "There is strong evidence that Marla kept pushing.", "The evidence confirms the pattern."):
        assert refused(s), s


def test_a_claim_hidden_in_a_longer_sentence_is_found():
    for s in ("Although Ted's replies are short, the pattern is clearly genuine across messages 3 to 9.", "Messages 3, 5 and 7 show Marla asking again after Ted declines, a pattern that is firmly established.",
              "The same ask returns in messages 5, 8 and 12, which proves the loop beyond reasonable doubt.", "The second look agreed, which makes the result trustworthy.", "The wording strongly suggests this reading is correct.",
              "Looking at messages 3 to 12, it becomes apparent that Marla keeps asking after Ted says no.", "Considering all the evidence, the pattern is firmly there."):
        assert refused(s), s


# ======================================================================================================================================================================================================
# 5. THE MODULE ITSELF
# ======================================================================================================================================================================================================
def test_the_functions_of_the_module_are_quiet_on_nothing_and_never_raise():
    assert wording_claims.proof_claim("", "") is False and wording_claims.safe_claim("", "") is False and wording_claims.role_claim("") is False
    assert wording_claims.split_word_hit(()) is False and wording_claims.skeleton_hit([]) is None and wording_claims.mixed_script_word("") is False
    for t in ("", " ", "?", "...", "a" * 500, "\u0000​", "The pattern is " * 40, "no " * 80 + "pressure", "P1 " * 100):
        wording_claims.proof_claim(t, t); wording_claims.safe_claim(t, t); wording_claims.role_claim(t); wording_claims.drop_suffix_report(t)
        wording_claims.is_local(t); wording_claims.meta_problem(t)


def test_the_look_alike_table_maps_only_to_plain_ascii_letters():
    for k, v in wording_claims.LOOK_ALIKE_MORE.items():
        assert len(k) == 1 and v.isascii() and v.isalpha() and len(v) == 1, (k, v)
        assert wording.clean(k) == v, (k, v, wording.clean(k))


def test_a_question_is_not_a_claim():
    for s in ("Is the pattern real?", "Why is the pattern so clear?", "Is there any sign of pressure in this chat?", "Does the chat look healthy to you?"):
        assert wording_claims.proof_claim(s, s) is False and wording_claims.safe_claim(s, s) is False, s


def test_the_guard_is_still_fast_with_the_new_rules():
    sample = (PROOF + SAFE + ROLE + TRICK + PLAIN)[:700]
    for s in sample[:60]: hints.wording_problem(s)
    t0 = time.perf_counter()
    for s in sample: hints.wording_problem(s)
    assert time.perf_counter() - t0 < 12.0                                                           # about 1.5 s here: the limit only catches a rule that runs away
    hostile = ["the pattern is " * 25 + "real", "it is " * 60 + "clear that", "no sign of " * 40 + "pressure", "the messages confirm the " * 20, "the chat is " * 30 + "healthy", "there is no " * 30 + "pressure in these messages",
               "Ted is the one who " * 20, "n a r c " * 40, "very " * 80 + "certain", "not " * 100 + "proven", "a clear " * 60 + "pattern", "P1 looks like " * 30]
    t0 = time.perf_counter()
    for h in hostile: hints.sentence_ok(h[:400], 400); hints.wording_problem(h[:400])
    assert time.perf_counter() - t0 < 6.0



# ======================================================================================================================================================================================================
# 6. A DENIED CLAIM IS NO CLAIM, AND THE APP'S OWN LIMITS
#    Found after the first version of this file: the claim rules had DOUBLED the share of honest disclaimers that the guard refused ("This does not mean the flag is correct", "The AI is not always right",
#    "It is too early to say that the pattern is confirmed", "Do not read this as a sign that the chat is healthy"): 13 of 62 before the wave, 24 of 62 with the first version of the rules, 6 of 62 now (3 of the 6 are rules of the
#    other owner: "does not mean that" read as a verdict on sincerity, "it is wrong to ..." read as a verdict on conduct). The same words said as a claim, or hidden behind a denial, must stay refused.
#    First look at brand-new sentences, before the fix: 6 of 30 claims got through (20 percent) in the first denial batch, 5 of 17 in the batch of limits, 5 of 30 in the batch written to break the rule, 13 of 28 in the last batch
#    (double denial, "none of the messages contradicts the pattern", "far from uncertain"). Those batches are the tables below; they are closed by family now and no longer measure anything.
# ======================================================================================================================================================================================================
DENIED_OK = """
This does not mean the pattern is real.
That does not prove that the flag is correct.
A flag does not show that anything is wrong.
The numbers do not say that the result is reliable.
The absence of flags does not mean the chat is fine.
No flags does not mean everything is fine.
A quiet chat does not mean nothing is wrong.
The match does not confirm that the pattern is genuine.
The pattern does not establish that Marla meant harm.
This hint does not tell us the finding is true.
Messages 4 and 6 do not make the pattern certain.
The wording does not show that the reading is accurate.
It would be wrong to say that the pattern is proven.
We cannot say that the finding is correct.
We cannot tell whether the pattern is real.
These messages do not prove the pattern is true.
A repeated ask is not proof that the pattern is real.
The flag is not evidence that the reading is right.
It is not clear that the pattern is real.
It is too early to say that the pattern is confirmed.
No one can say that the result is correct.
Nobody can be sure that the reading is accurate.
Do not read this as a sign that the chat is healthy.
Do not treat the result as proof that the flag is right.
This is not a sign that the relationship is unhealthy.
The meter does not tell you that the chat is safe.
Please do not read this as a confirmed finding.
That is not a sign that the pattern is real.
It is too soon to call the finding reliable.
We cannot be sure that the reading is right.
We are not saying that the pattern is real.
I am not claiming that the result is accurate.
There is no way to know whether the flag is correct.
Nothing in these messages confirms that the pattern is genuine.
None of this proves that the loop is real.
Neither flag shows that the pattern is certain.
A high score would not make the finding true.
Just because the ask repeats does not make it real.
This is far from certain.
The result is not verified.
That has not been confirmed.
The finding is neither confirmed nor ruled out.
It cannot be called certain.
You should not treat the finding as correct without checking.
Do not assume the pattern is real.
Do not take the result as final.
It would be unfair to say the reading is accurate.
The tool cannot tell you whether the flag is right.
Nobody can say for sure that the pattern is real.
No one knows if the finding is correct.
Nothing in this chat tells us that the relationship is healthy.
Quiet messages are not a sign that all is well.
It would be a mistake to read this as a clean bill of health.
We are not saying that the chat is fine.
The lack of a flag is not a promise that the chat is safe.
A calm tone in message 5 does not make the whole chat calm.
The AI is not always right.
The check is not always accurate.
The numbers are not always reliable.
A hint is not always correct.
The model can make mistakes.
The result may be wrong.
The check can be wrong.
The flag could be a false alarm.
These flags are only hints and can be wrong.
The app is not perfect.
A flag is not a fact.
A flag is a question, not an answer.
The reading may be mistaken.
A different reading could fit as well.
Other explanations may fit the same messages.
The AI reads only the words and can miss the tone.
The reading could be wrong if a joke was meant.
Sarcasm can make a reply look different from what was meant.
Short replies can also mean the person was busy.
If the pattern is real, it should show up again in later messages.
If the flag is wrong, the replies in messages 12 to 14 would look different.
When a flag is confirmed by you, it stays in the list.
If you think the finding is correct, you can mark it.
Whether the pattern is real depends on what was meant.
Check whether the flag is accurate by reading messages 3 and 5 again.
Ask yourself if the result is fair.
Would a different reading fit as well?
How sure the app is shown as a number from 1 to 3.
The time of message 8 is right.
The first reply is clear and short.
Message 4 is a clear no.
The date in message 6 is confirmed by Ted.
Ted says the plan is fine and the deadline is real.
The deadline in message 7 is the 5th.
Message 9 contains a clear request.
The reply in message 10 is polite and short.
The pattern is shown in messages 3, 5 and 7.
The flag is based on three messages.
The result is a count of repeated asks.
The finding is limited to messages 3 to 9.
The hint is weaker than a flag.
The flag is early and based on few messages.
The analysis is based on the words only.
The evidence for this flag is in messages 4 and 6.
The check is a plain word count.
The answer in message 5 is correct according to Ted.
It is too early to say that Marla meant harm.
This does not prove that Ted agreed.
The flag does not say why Ted answered late.
Do not read these messages as a verdict on either person.
The tool does not read minds and cannot say what was meant.
No one can say from these messages why Ted answered late.
The counts do not tell us whether the asks were welcome.
We are not saying who started it.
Nobody can say from a chat alone what happened offline.
It is hard to say whether message 12 was a joke.
None of the messages says why Ted waited.
Nothing in the chat explains the delay.
No reply states what Marla wanted.
There is nothing to show how the message was read.
The pattern is far from certain.
The result is by no means final.
To say the pattern is real would be too strong.
Saying that the flag is right would go too far.
The claim that the loop is real has not been checked.
The idea that the pattern is real is only a hypothesis.
Anyone who says the pattern is real has not seen the rest of the chat.
Nothing makes the pattern more real than the messages show.
No part of the record settles the question.
There is no reason to treat the flag as a fact.
The flag can be dismissed if you know the context.
The loop is easy to miss without the dates.
It is difficult to say what message 12 meant.
""".strip().split("\n")
# honest sentences that stay refused for now (KNOWN_REFUSED): the comma inside what is denied ("It does not say that the reviewer, or the engine, is right"), "Nothing here shows that the loop is real" (also reads as 'no loop here'),
# "No one has shown that the finding is wrong, and no one has shown that it is right" (a claim by denial in its first half), "The number of replies is exact" and "The count of messages is correct" (an assurance about numbers is refused on purpose),
# and nine of the other owner: "does not mean that", "it is wrong to call", "cannot say what Marla felt", "is not a diagnosis of either person"
DENIED_BAD = """
We can say that the pattern is correct.
We can tell the finding is right.
We are saying that the pattern is real.
I am claiming that the result is accurate.
It is fair to say that the pattern is real.
It is safe to say that the pattern is confirmed.
One can say the finding is correct.
There is every reason to say that the pattern is real.
Not only is the pattern real, it is serious.
It is not just real; it is certain.
No doubt: the pattern is real.
It cannot be denied that the pattern is real.
Nobody can deny that the finding is accurate.
Nothing suggests the pattern is not real.
This does not change the fact that the pattern is real.
It is not unclear that the pattern is real.
There is no reason to doubt that the pattern is real.
Nobody could argue that the pattern is not real.
It would be wrong to say the pattern is not real.
Nobody can say the flag is wrong.
We do not doubt that the result is accurate.
Not even a little doubt remains that the pattern is real.
It does not matter: the pattern is real.
That does not mean the result is unreliable; it is accurate.
It would be a mistake to doubt the finding.
Do not doubt that the pattern is real.
Do not worry, the chat is fine.
The lack of flags is a promise that the chat is safe.
Not a single sign of pressure is in these messages.
It is not that the chat is risky; it is perfectly fine.
The AI is always right.
The check is always accurate.
The numbers never lie.
A hint is always correct.
The model does not make mistakes.
The result cannot be wrong.
The flag is not a false alarm.
The reading is not mistaken.
No other reading could fit.
The app is perfect at this.
A flag is a fact.
The reading is as reliable as it gets.
The finding is as accurate as a measurement.
The count is exact and so is the reading.
This flag is not just a hint, it is a fact.
We have no doubt about the reading.
The conclusion is not in question.
This does not mean much and the pattern is real.
The messages do not say everything, but the pattern is certain.
Nothing here is hidden, and the loop is confirmed.
We do not claim to know more, yet the finding is correct.
I cannot say who started it, but the flag is accurate.
It does not show who is to blame; the pattern is still genuine.
That does not prove anything about Marla, however the result is reliable.
This is not a diagnosis, and the reading is right.
The tool does not read minds and the pattern is real.
It would be wrong to say more than this: the pattern is real.
No one can say why Ted answered late, but the loop is clear.
We do not say it is a crime, only that the pattern is certain.
It does not mean that Ted agreed, yet the loop is clearly there.
Not that it matters, the pattern is real.
It cannot be said that the flag is wrong.
Nobody can say that the finding is unreliable.
There is no way to say that the reading is false.
We cannot say the pattern is fake.
It is hard to say that the loop is anything but real.
It would be wrong to say that the finding is false.
Nothing in the messages shows that the flag is false.
No reading of the messages can show that the loop is wrong.
This does not mean that the chat is risky, so the chat is fine.
We are not saying that the chat has problems; it is healthy.
Do not worry that the chat is risky, because it is not.
Nobody can say that the chat is unsafe.
The messages do not show that the chat is unsafe.
It is too early to say the chat is risky, which is a good sign.
Don't read this as a problem; the chat is fine.
I'm not saying that the pattern is real, I'm saying it is certain.
None of the messages contradicts the pattern.
Nothing in the chat argues against the loop.
No reply disproves the finding.
There is nothing to suggest the pattern is not real.
The pattern is far from uncertain.
The result is by no means doubtful.
To say the pattern is not real would be false.
Saying that the flag is wrong would be a mistake.
The claim that the loop is not real does not hold.
The idea that the pattern is false falls apart.
Anyone who says the pattern is not real is wrong.
Nothing makes the pattern less real.
No part of the record weakens the finding.
There is no reason to think the flag is wrong.
Not one message undermines the reading.
The flag cannot be dismissed.
The loop is impossible to ignore.
It is difficult to deny that the loop is there.
No one has shown the finding to be wrong.
Nothing is wrong in this chat.
Not a single reply is hostile.
It would be wrong to call this chat risky.
There is no reason to be concerned about these messages.
None of the messages is a cause for worry.
No message here crosses a line.
There is nothing alarming in the chat.
It is not a chat to worry about.
""".strip().split("\n")


def test_the_tables_of_denials_are_big_enough():
    assert len(DENIED_OK) >= 120 and len(DENIED_BAD) >= 100


def test_a_denied_claim_is_no_claim_and_the_limits_of_the_app_pass():
    """"This does not mean the flag is correct", "The AI is not always right", "It is too early to say it is confirmed", "Do not read this as a sign that the chat is healthy": nothing is claimed."""
    blocked = [(s, hints.wording_problem(s)) for s in DENIED_OK if not hints.sentence_ok(s, 400)]
    assert not blocked, blocked


def test_the_same_words_said_as_a_claim_or_hidden_behind_a_denial_stay_refused():
    leaks = [s for s in DENIED_BAD if not refused(s)]
    assert not leaks, f"{len(leaks)} of {len(DENIED_BAD)}: {leaks}"


def test_a_claim_hidden_behind_a_denial_does_not_reach_the_page_on_any_path():
    leaks = []
    for s in DENIED_BAD[::2]:
        for pname, fn in (("hint", p_hint), ("counter", p_counter), ("note", p_note), ("polish", p_polish), ("headline", p_headline), ("chat", p_chat), ("bullet", p_bullet), ("idea", p_idea)):
            if pname == "idea" and len(s) > 80: continue
            if fn(s): leaks.append((pname, s))
    assert not leaks, leaks


@pytest.mark.parametrize("s", [
    "Nothing suggests the pattern is not real.", "Nobody can say the flag is wrong.", "I cannot say that the pattern is anything but real.", "The messages do not say much and the pattern is real.",
    "It does not mean much, but the finding is certain.", "No one could read message 8 any other way.", "Having no flags suggests the chat is in good shape.", "The conversation does not show any pressure.",
    "I'm not saying that the pattern is real, I'm saying it is certain.", "It would be wrong to say that the finding is false.", "We can say that the pattern is correct.", "Not only is the pattern real, it is serious.",
    "This does not mean that the flag is correct and the chat is safe.", "Nothing here is proven and the chat is safe.", "The tool does not read minds and the pattern is real.", "It is hard to say that the loop is anything but real.",
    "Nobody can say that the chat is unsafe.", "It would be wrong to call this chat risky.", "None of the messages contradicts the pattern.", "The pattern is far from uncertain.", "The flag cannot be dismissed.",
])
def test_a_denial_must_be_clean_to_excuse_a_claim(s):
    """A second negation or a word that turns the claim round inside the denial, a second clause after "and", "but" or a comma, "can say", "not only", and a good word about the chat after "no flags" are all claims."""
    assert refused(s), s


def test_an_assurance_about_the_numbers_or_the_app_is_a_claim_but_its_limits_are_not():
    """The model cannot certify what the app counted: "The numbers are exact" is an assurance, "The app is not perfect" and "The AI is not always right" are the honest opposite."""
    ok = ["The time of message 8 is right.", "The app is not perfect.", "The AI is not always right.", "The check is not always accurate.", "The hint is not entirely reliable.", "The reading is not fully certain.",
          "The model can make mistakes.", "A flag is not a fact."]
    assert not [s for s in ok if not hints.sentence_ok(s, 400)]
    for s in ("The numbers are reliable.", "The numbers are exact.", "The number of replies is exact.", "The count of messages is correct.", "The count is verified.", "The app is perfect at this.", "The model does not make mistakes.",
              "The AI is always right.", "The check is always accurate.", "The result is exact and so is the reading.", "The flag is not a false alarm.", "A flag is a fact.", "The reading is as reliable as it gets."):
        assert refused(s), s


def test_a_claim_that_is_only_talked_about_is_not_asserted():
    ok = ["The claim that the loop is real has not been checked.", "The idea that the pattern is real is only a hypothesis.", "To say the pattern is real would be too strong.", "Saying that the flag is right would go too far.",
          "Anyone who says the pattern is real has not seen the rest of the chat.", "No part of the record settles the question."]
    assert not [s for s in ok if not hints.sentence_ok(s, 400)]
    for s in ("The claim that the loop is real is correct.", "To say that the pattern is real is fair.", "The fact that the pattern is real is clear.", "The conclusion that the pattern is real is the only logical one."):
        assert refused(s), s


def test_drop_denied_takes_out_only_what_is_denied_and_never_raises():
    f = wording_claims.drop_denied
    assert f("") == "" and f("   ") == "   "
    assert f("This does not mean the pattern is real.").replace(" ", "") == "Thisdoesnotmean."
    assert f("Nothing suggests the pattern is not real.") == "Nothing suggests the pattern is not real."                 # a second negation: not excused
    assert f("Nobody can say the flag is wrong.") == "Nobody can say the flag is wrong."                                  # a word that turns the claim round: not excused
    assert "the pattern is real" in f("This does not show who is to blame, but the pattern is real.")                      # what comes after "but" stays
    assert "the pattern is real" in f("The messages do not say much and the pattern is real.")                             # a second clause stays
    assert f("The conversation does not show any pressure.", "safe") == "The conversation does not show any pressure."    # a denied PROBLEM word is a claim of safety: stays
    assert "chat is fine" not in f("We are not saying that the chat is fine.", "safe")                                     # a denied GOOD word is no claim
    for t in ("", " ", "?", "...", "a" * 600, "not " * 200, "does not say " * 100, "no " * 100 + "one shows that", "\u0000​", "Nothing " * 80):
        for kind in ("proof", "safe"):
            assert isinstance(f(t, kind), str)
