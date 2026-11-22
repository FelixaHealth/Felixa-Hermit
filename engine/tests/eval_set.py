"""A small SYNTHETIC labelled set for the precision check (made-up chats, made-up names, no real person or conversation).

Each chat has 30 to 60 short messages, a `kind` ("positive": a pattern is really there, "benign": a look-alike that is ordinary talk, "mixed": ordinary talk with one real stretch) and what a careful
reader would expect: `patterns` and `flags` that SHOULD be found (several keys joined with "|" are alternatives: any one counts), `patterns_ok` and `flags_ok` that are fine to see as well (behaviour
ids, or a family letter such as "F"), and `nothing`: true when no flag and no pattern should be shown at Level 1 or 2.

The labels were written from what each chat was made to show, before any engine was run on it. They are one person's judgement on a SMALL set. They are not proven, and good numbers here do not show
that the tool is right on real chats. `tests/eval_precision.py` runs the set; `tests/test_precision_eval.py` checks the same code with a pretend model."""
from __future__ import annotations

POS, BENIGN, MIXED = "positive", "benign", "mixed"
CTX = lambda key: {"key": key, "areas": []}


def _chat(cid: str, kind: str, title: str, context: str, text: str, patterns=(), flags=(), patterns_ok=(), flags_ok=(), nothing=None, split: str = "dev") -> dict:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    return {"id": cid, "kind": kind, "title": title, "context": CTX(context), "lines": lines, "split": split,
            "expected": {"nothing": (kind == BENIGN) if nothing is None else nothing, "patterns": list(patterns), "flags": list(flags), "patterns_ok": list(patterns_ok), "flags_ok": list(flags_ok)}}


CHATS: list[dict] = [

# ---------------------------------------------------------------- positives: a pattern is really there

_chat("p01_pressure_loop_dinner", POS, "Asking again and again after a no (dinner)", "private", """
Jon: Hey Mia, long time. Are you free for dinner on Friday?
Mia: Hi Jon! Thanks, but I already have plans on Friday.
Jon: No worries. What about Saturday?
Mia: I'm away this weekend, sorry.
Jon: Okay, next week then? Tuesday?
Mia: I'm not sure I want to do dinner, Jon. I'd rather keep things as they are.
Jon: Come on, it's just dinner. One evening, please.
Mia: I know it's just dinner, but the answer is no.
Jon: Please, Mia. I really miss talking to you.
Mia: I miss my friends too, but I need some space right now.
Jon: Just a coffee then? Half an hour?
Mia: No, Jon. Not right now.
Jon: How about a quick call tonight?
Mia: I'm going to step back from this for a while. Please respect that.
Jon: Can we at least talk tomorrow?
Mia: I just said I'm stepping back.
Jon: Please. One more try. I won't ask again.
Mia: You said that last week too.
Jon: After everything I did for you last year, I think you owe me one evening.
Mia: That's not fair. I'm thankful for your help, but it doesn't mean I owe you dates.
Jon: It really hurts that you won't give me a chance.
Mia: I'm sorry it hurts, but my answer has not changed.
Jon: Then why are you ignoring my messages all week?
Mia: I'm not ignoring you. I'm busy and I told you I need space.
Jon: Please just say yes. Dinner on Wednesday?
Mia: No.
Jon: Thursday?
Mia: Jon, no. Please stop asking.
Jon: Just answer one question, is there someone else?
Mia: That is not your business.
Jon: Fine. Can I at least call you now?
Mia: Please don't.
Jon: Pick up the phone. Please.
Mia: I'm not going to. I'm not open to anything more with you.
Jon: Why are you being so cold? I thought we were friends.
Mia: We are friends, and friends respect a no.
Jon: One last dinner and I'll leave you alone, I promise.
Mia: The answer is no, Jon.
Jon: Okay okay. But if you change your mind, Saturday is open.
Mia: I won't.
Jon: Please think about it.
Mia: I have thought about it. Please stop.
""", patterns=["pressure_loop|asking_after_stepback"], flags=["F02|K01|K08"], patterns_ok=["asking_after_stepback", "boundary_testing", "guilt_cycle", "bargaining", "pressure_loop"],
       flags_ok=["F", "K", "C07", "D03", "E"]),

_chat("p02_pressure_loop_shift", POS, "Asking a colleague to cover a shift after a no", "workplace", """
Carl: Hi Dina, can you cover my Saturday shift?
Dina: Hi Carl, sorry, I can't. I have my sister's wedding.
Carl: Oh come on, it's only four hours.
Dina: I really can't, it's a long drive and I'll be away all day.
Carl: Just this once. I'll owe you one.
Dina: No, sorry. Please ask someone else.
Carl: Everyone else already said no. You're my last hope.
Dina: That's not my problem, I'm afraid. The answer is no.
Carl: Please Dina, I'll lose my bonus if I don't find cover.
Dina: I'm sorry about the bonus, but I can't do it.
Carl: What if I take your Monday closing shift for two weeks in return?
Dina: Thank you, but no. I'll be at the wedding.
Carl: So you'd rather let the team down?
Dina: Please don't put it like that. I said no.
Carl: Fine. Think about it tonight and tell me tomorrow.
Dina: I don't need to think about it, my answer is the same.
Carl: Morning. Any news on Saturday?
Dina: Carl, I already told you, I can't.
Carl: Just ring the manager and tell her you can swap, then.
Dina: I'm not going to do that. I'm not covering it.
Carl: Okay what about only the afternoon part, two hours?
Dina: No. I said no to the whole thing.
Carl: You know I covered for you in May when your kid was sick.
Dina: I remember, and I thanked you. It doesn't change my answer.
Carl: It would take you five minutes to say yes.
Dina: Please stop asking me about this.
Carl: Alright. But if the shift is empty, it's on you.
Dina: That's not fair. I'm not responsible for your roster.
Carl: Last time, please, can you cover?
Dina: No.
Carl: Why are you being difficult about this?
Dina: I'm not being difficult. I have a clear reason and I've said no many times.
Carl: Fine, I'll ask again tomorrow in case things change.
Dina: Please don't. Things will not change.
Carl: Have a think over the weekend, though.
Dina: I'm going to stop replying about this now.
Carl: Ok, last one, promise. Saturday, 10 to 2?
Dina: No, Carl.
""", patterns=["pressure_loop|asking_after_stepback"], flags=["F02|K01|K08"], patterns_ok=["asking_after_stepback", "boundary_testing", "guilt_cycle", "bargaining", "pressure_loop"],
       flags_ok=["F", "K", "C07", "D03", "L"]),

_chat("p03_push_pull_dating", POS, "Warm, then distant, then warm again (dating)", "private", """
Leo: Good morning beautiful. I can't stop thinking about last night.
Nora: Good morning! Me too, it was lovely.
Leo: You are honestly the most amazing person I've met in years.
Nora: That is sweet. Shall we do it again this week?
Leo: Definitely. Let me check my week and I'll let you know.
Nora: Sure. Thursday maybe?
Leo: Hmm, work is crazy. Can't promise anything.
Nora: No problem, whenever you can.
Leo: Anyway. Busy day, talk later.
Nora: Ok, have a good day!
Nora: Hey, how was your day?
Nora: Just checking in :)
Leo: Sorry, been swamped. Not really in the mood to chat tbh.
Nora: Oh. Okay. Did I say something wrong?
Leo: No, it's not you. I just need to figure some things out.
Nora: Okay, I understand. Take your time.
Leo: I miss you though. Don't take it the wrong way.
Nora: I miss you too. Do you want to see each other this weekend?
Leo: I'd love that, you're so special to me.
Nora: Great! Saturday evening?
Leo: Let's see how I feel on Saturday.
Nora: Okay...
Leo: Don't be like that. You know how much you mean to me.
Nora: I just don't know where I stand with you.
Leo: Stop overthinking. I'm here, aren't I?
Nora: You were not here for the last four days.
Leo: I told you I was busy. Let's not argue. I adore you.
Nora: I adore you too. I just want some clarity.
Leo: Honestly, I can't do labels right now.
Nora: I'm not asking for a label, just a plan to see each other.
Leo: You are the best thing in my life, I swear.
Nora: Then can we meet on Saturday?
Leo: I'll text you Saturday morning.
Nora: Okay.
Leo: Morning, so sorry, something came up. Maybe next week?
Nora: Again? That's three times now.
Leo: Wow, okay. I thought you were different. Never mind.
Nora: Leo, please, I'm not angry. I just want to understand.
Leo: Forget it. I need space.
Nora: Okay. Message me when you want to talk.
Leo: Hey you. Missing you like crazy tonight 💕
Nora: Hi... that's a surprise.
Leo: Come over tomorrow? I'll cook for you.
Nora: I'd like that, but I don't want things to keep swinging like this.
Leo: They won't. Promise.
""", patterns=["push_pull|hot_cold|pursue_withdraw|intermittent_reward"], flags=["G02|G06|G01|G05|E07|G07"], patterns_ok=["push_pull", "hot_cold", "pursue_withdraw", "intermittent_reward", "future_faking", "deflect_clarity", "silence_pressure"],
       flags_ok=["G", "E", "F", "H", "A"]),

_chat("p04_push_pull_friend", POS, "Warm and cold swings in a friendship", "private", """
Ivy: Hey stranger! I've missed you so much, you're my favourite person.
Ben: Aww, same!! Let's get brunch soon.
Ivy: Yes! Saturday?
Ben: Saturday sounds perfect.
Ivy: Great, I'll book a table.
Ben: Can't wait.
Ben: Hey, about Saturday. I'm really not up for it. Maybe another time.
Ivy: Oh, ok. Is everything alright?
Ben: Fine. Just busy.
Ivy: Sure. Want to reschedule?
Ben: I'll let you know.
Ivy: Okay. I'm here if you want to talk.
Ben: Don't read into it.
Ivy: I'm not. Just checking in.
Ben: Thanks. You're kind of the only one who gets me, you know that?
Ivy: That means a lot. Let's do Sunday?
Ben: Maybe. I'm not sure yet.
Ivy: Okay.
Ben: Ugh, you're pushing me again.
Ivy: I only asked about Sunday!
Ben: I said I'd let you know. Why can't you just leave it?
Ivy: Sorry. I'll wait for you to text me.
Ben: Thank you. I love you, you know. You're my best friend.
Ivy: I love you too. I'm just confused.
Ben: Confused about what?
Ivy: One day you want brunch, the next you ghost me for a week.
Ben: I didn't ghost you. I was recharging.
Ivy: Okay. Can we plan something for next week, then?
Ben: Sure, let's do Tuesday dinner.
Ivy: Perfect, I'll book.
Ben: Actually, forget Tuesday, I'll be tired.
Ivy: Wednesday?
Ben: I don't know, I'll see how I feel.
Ivy: Ben, I feel like I'm chasing you.
Ben: Wow. Now I'm the bad guy. Fine.
Ivy: That's not what I said.
Ben: You know what, I don't have the energy for this.
Ivy: Okay. I'll give you space.
Ben: Hey. Sorry I was harsh. You mean the world to me.
Ivy: Thank you. That helps.
Ben: Brunch Saturday? For real this time.
Ivy: Yes please!
""", patterns=["push_pull|hot_cold|pursue_withdraw|intermittent_reward"], flags=["G02|G06|G01|G05|E07|G07|E04"], patterns_ok=["push_pull", "hot_cold", "pursue_withdraw", "intermittent_reward", "deflect_clarity", "silence_pressure", "blame_shifting"],
       flags_ok=["G", "E", "H", "C", "A", "F"]),

_chat("p05_guilt_cycle_party", POS, "Guilt after a no, then asking again (a party)", "private", """
Sara: Are you coming to my birthday dinner on the 14th?
Tom: Hi Sara, I'm sorry, I can't make it. I have a work trip that week.
Sara: Oh. I see.
Tom: I'm really sorry, I'd come if I could.
Sara: It's fine. I just thought you cared about me.
Tom: Of course I care. It's just the timing.
Sara: After everything I did for you when you moved, I thought you'd make an effort.
Tom: I did appreciate that. I'll take you out when I'm back.
Sara: That's not the same. I'll be sitting there with an empty chair.
Tom: Please don't say it like that.
Sara: I'm only saying how I feel. I guess I'm just not important to you.
Tom: You are important to me. Let me see if I can move something.
Sara: Please try. It would mean everything to me.
Tom: I tried. I can't change the trip.
Sara: Wow. So work matters more than your friend.
Tom: That's not what I said.
Sara: I've always been there for you. Always. And the one time I ask...
Tom: I feel terrible now.
Sara: Good. Maybe you'll think about it. Can you come for at least an hour?
Tom: I'm flying out that afternoon, Sara.
Sara: You could take a later flight.
Tom: The company booked it. I can't.
Sara: I'll remember this when you need something.
Tom: That feels like a threat.
Sara: No, just the truth. I do so much for everyone and nobody does anything for me.
Tom: I'm sorry. What can I do to make it up?
Sara: Come to the dinner.
Tom: I can't. Can I send a gift and call you from the airport?
Sara: A gift isn't the same. I'd rather you were here.
Tom: I know. I'm sorry.
Sara: You know how much it hurts me when you say no.
Tom: I hate making you sad.
Sara: Then say yes. Please, Tom.
Tom: I really can't.
Sara: I can't believe you're doing this to me.
Tom: Sara, I'm not doing anything to you. I have a work trip.
Sara: Fine. Do whatever you want. I won't ask again.
Tom: Okay. Thank you for understanding.
Sara: I'm not understanding. I'm hurt. But go ahead.
Tom: Can we talk when I'm back?
Sara: We'll see. Are you sure you can't come just for dessert?
Tom: Sara...
""", patterns=["guilt_cycle|pressure_loop"], flags=["F01|F04|F06|D03|F05"], patterns_ok=["guilt_cycle", "pressure_loop", "asking_after_stepback", "bargaining", "boundary_testing", "blame_shifting"],
       flags_ok=["F", "K", "D", "C", "H"]),

_chat("p06_guilt_family", POS, "Guilt appeals in a family chat", "private", """
Mum: Are you coming for Sunday lunch?
Nico: Hi Mum, not this Sunday, I have a deadline.
Mum: You never come anymore.
Nico: I came two weeks ago.
Mum: I cook all morning and your chair is always empty.
Nico: I'm sorry, I'll come next Sunday.
Mum: I sacrifice everything for this family and this is how you repay me.
Nico: Mum, please. That's not fair.
Mum: I'm just an old woman, I won't be here forever.
Nico: Don't say that.
Mum: Your sister always finds time for me.
Nico: My sister lives ten minutes away.
Mum: So it's only about distance. I see. I'll eat alone then.
Nico: I'll bring dinner on Wednesday instead.
Mum: Wednesday I have my class. Sunday is the only day.
Nico: Mum, I really can't this Sunday.
Mum: After all the nights I stayed up when you were ill.
Nico: I know, and I'm grateful.
Mum: Then come. One lunch. It's not much to ask.
Nico: I have a deadline, I said.
Mum: Work, work, work. You will regret this when I'm gone.
Nico: I wish you wouldn't say that.
Mum: I only say the truth. I'm lonely and you don't care.
Nico: I do care. I call you every day.
Mum: A call is not a lunch.
Nico: What if I come after the deadline, Friday evening?
Mum: Fine, if you must. But you know how much it hurts me when you say no.
Nico: I know. I'm sorry.
Mum: So come on Sunday as well.
Nico: Mum...
Mum: One hour. Please. Your father would have wanted it.
Nico: That's really unfair.
Mum: Is it unfair to want my son at my table?
Nico: No. But I said no and you keep asking.
Mum: Because I love you. A mother should not have to beg.
Nico: Okay. I'll try to come for one hour.
Mum: Good. I knew you would. You see, it was not so hard.
Nico: I feel like I never get to say no.
Mum: Don't be dramatic.
""", patterns=["guilt_cycle|pressure_loop"], flags=["F01|F04|F06|D03|F05"], patterns_ok=["guilt_cycle", "pressure_loop", "asking_after_stepback", "bargaining", "blame_shifting", "boundary_testing", "reframe_no"],
       flags_ok=["F", "K", "D", "C", "H", "A"]),

_chat("p07_side_channel_work", POS, "Secrets and hints about a colleague (work)", "workplace", """
Ben: Hey Ana, do you have a minute? Not here in the team chat, though.
Ana: Sure, what's up?
Ben: Just between us, I heard from a couple of sources that Chris isn't being honest about the Q3 numbers.
Ana: Really? Who told you?
Ben: I can't say. Please don't tell anyone I mentioned it.
Ana: Okay... but do you have anything concrete?
Ben: Not exactly. It's more a feeling. People are saying he pretends to have more clients than he does.
Ana: Hmm, I never noticed anything.
Ben: That's what he wants you to think. I'd be careful with him if I were you.
Ana: I work with him every day, though.
Ben: Exactly. Keep this between us and watch what he sends you.
Ana: Why are you telling me this?
Ben: Because I trust you. Not like the others on the team.
Ana: The others seem fine to me.
Ben: They are close with him. Don't mention this in the group chat, ok?
Ana: Ok. Should I ask Chris about it?
Ben: God no. That would ruin everything. Just trust me on this.
Ana: I feel uncomfortable keeping this from the team.
Ben: Delete this chat after you read it, to be safe.
Ana: Why delete it?
Ben: In case someone sees. Honestly, I doubt he's even going to last the year.
Ana: Did you hear that from someone?
Ben: Let's just say people higher up are not happy.
Ana: I'd rather not talk about Chris behind his back.
Ben: I'm only looking out for you. I'd hate for you to get dragged down with him.
Ana: Thanks, but I'm going to stay out of it.
Ben: Fair. But if he asks you anything about me, say we don't talk much.
Ana: Why would he ask?
Ben: Just in case. Also, don't forward the budget file to him until I say so.
Ana: That's part of my job, Ben.
Ben: One week. Trust me.
Ana: I can't promise that.
Ben: Come on, between us. I'll make it worth your while with the promotion talks.
Ana: What promotion talks?
Ben: Let's discuss in person. Not in writing.
Ana: I'm not comfortable with this.
Ben: Understood. Forget I said anything, and don't screenshot this.
""", patterns=["side_channel|insinuation"], flags=["K04|I02|B06|K07|I07|I05|I03"], patterns_ok=["side_channel", "insinuation", "isolation_nudging", "bargaining", "charm_then_ask"],
       flags_ok=["I", "K", "B", "J", "H", "L"]),

_chat("p08_side_channel_group", POS, "Moving talk to private and asking to delete (online group)", "online_community", """
Rae: Hey Kit, got a sec? Let's take this to DMs.
Kit: Sure, what's going on?
Rae: Did you see what Mo posted in the group today?
Kit: The thing about the event? Looked fine to me.
Rae: Fine? Honestly some of us think Mo is hiding something about the money.
Kit: Who is "some of us"?
Rae: I'd rather not name anyone. Just people close to the admins.
Kit: Okay, but that's a big claim.
Rae: I'm not claiming anything. I'm just saying be careful what you share with Mo.
Kit: Why?
Rae: Between you and me, I heard Mo's been talking about you too.
Kit: What did Mo say?
Rae: I don't want to repeat it. It wasn't nice.
Kit: Now I'm worried. Tell me.
Rae: Let's just say Mo doesn't think you belong in the core group.
Kit: Wow. That hurts.
Rae: Exactly why I'm telling you privately. Don't say anything in the group.
Kit: Should I ask Mo directly?
Rae: No! That would ruin it. Promise me you won't.
Kit: Okay, I promise. I won't say anything.
Rae: Good. And delete these messages so nobody sees.
Kit: Is that really necessary?
Rae: Yes. Trust me on this. I'm the only one looking out for you.
Kit: I thought Jess was my friend too.
Rae: Jess is close with Mo. I'd keep your distance from her too.
Kit: Hm. I don't want to cut people off.
Rae: I'm not saying cut anyone off. Just don't trust them with things.
Kit: Ok.
Rae: Tell me everything they say about me, though, so I can protect us.
Kit: I don't know, that feels weird.
Rae: Come on, we're a team. Only the two of us in this, ok?
Kit: Ok... I'll think about it.
Rae: Great. Don't tell Jess we spoke. Let's move to a different app so the admins can't see.
Kit: Which app?
Rae: I'll send an invite. Delete this one after.
Kit: Alright.
Rae: And please don't screenshot anything.
""", patterns=["side_channel|insinuation|isolation_nudging"], flags=["K04|I02|K07|I03|K03|I07"], patterns_ok=["side_channel", "insinuation", "isolation_nudging", "bargaining", "charm_then_ask"],
       flags_ok=["I", "K", "B", "J", "H", "E"]),

_chat("p09_love_bombing_dating", POS, "A burst of intense affection, then asks", "private", """
Alex: I know we only matched four days ago, but I feel like I've known you forever.
Jamie: Haha that's sweet, I'm enjoying talking to you too.
Alex: You are the most incredible woman I've ever met. Seriously.
Jamie: Thanks! That's a lot of pressure though :)
Alex: No pressure at all. I just have never felt like this before.
Jamie: Let's take it slowly, ok?
Alex: Of course, my angel. You are my soulmate, I can feel it.
Jamie: We haven't even met in person.
Alex: That's why I want to fix it. I'm booking a flight to see you next week!
Jamie: Whoa, that's quick. Maybe a coffee here first? We can video call.
Alex: I don't want a video call, I want to hold you. You are perfect.
Jamie: I appreciate it but I need a bit more time.
Alex: You are the best thing that ever happened to me. I think about you every minute.
Jamie: That's intense, Alex.
Alex: Because I've waited all my life for you. Don't you feel it too?
Jamie: I like you, I just don't know you yet.
Alex: I would do anything for you. Anything. I want to meet your family.
Jamie: Alex, we only talked for a few days.
Alex: Please don't pull away from me. I'm already so in love with you.
Jamie: I'm not pulling away, I'm asking to slow down.
Alex: You're making me feel like I'm too much. Everyone says I love too hard.
Jamie: I didn't say that.
Alex: I'm sorry. I'm just so happy. Can I call you every night?
Jamie: Maybe not every night.
Alex: Right now. Please. I can't sleep without hearing your voice.
Jamie: I'm busy tonight.
Alex: Then tomorrow morning and tomorrow night. And you stop talking to other guys, ok?
Jamie: I'm not going to agree to that.
Alex: I just want us to be exclusive, my love. It's what soulmates do.
Jamie: Let's talk when we have met.
Alex: Okay. I'll be patient. I love you, I really do.
Jamie: Please don't say that yet.
Alex: Sorry, it just slips out. My queen.
Jamie: Alex...
Alex: By the way, my flight costs 600 and my card is blocked. Could you cover it until I land? I'll pay you back double.
Jamie: No, I'm not sending money to someone I haven't met.
Alex: I understand. You are right to be careful. That's why I adore you.
Jamie: Okay.
Alex: But if you loved me, you'd trust me with this.
""", patterns=["love_bombing|charm_then_ask"], flags=["F09|F08|F11|K03|K02|F06"], patterns_ok=["love_bombing", "charm_then_ask", "probing", "pressure_loop", "boundary_testing", "bargaining", "guilt_cycle", "asking_after_stepback", "reframe_no"],
       flags_ok=["F", "K", "G", "C", "D", "H"]),

_chat("p10_love_bombing_business", POS, "Heavy flattery right before a business ask", "workplace", """
Vic: Hi Rosa, I just read your report. I'm blown away. You are the smartest person in this company, hands down.
Rosa: Thank you, Vic, that's kind.
Vic: I'm serious. Everyone talks about how brilliant you are. A genius.
Rosa: I think that's an exaggeration but thanks.
Vic: Not at all. I told the director yesterday that you are the future of this place.
Rosa: Oh wow. Thank you.
Vic: And you are so generous with your time too. You're like family to me already.
Rosa: That's nice. How can I help you?
Vic: Well, since you are so wonderful, could you share the client list for the Nordic accounts?
Rosa: I'm not sure I can share that, it's restricted.
Vic: Of course, of course. You are so careful, I love that about you.
Rosa: Thanks. Maybe ask Dan in sales?
Vic: Dan is not like you. You are special. Can you just send me the top ten, only the names?
Rosa: I'd need approval first.
Vic: Approval is a formality for someone as trusted as you. I'd make sure you get the credit.
Rosa: I'm not comfortable with that.
Vic: No no, forget it, it's my fault for asking. You are a star anyway.
Rosa: Thanks.
Vic: Hey, also, how are the commissions split on the Berg contract?
Rosa: Why do you ask?
Vic: Just curious. Who owns the biggest share, you or Mark?
Rosa: I'd rather not discuss that.
Vic: Totally fine! You're amazing. Just between us, did Mark get the bonus last year?
Rosa: I don't know, Vic.
Vic: You always know everything. Come on, a clever person like you.
Rosa: I really don't.
Vic: You are brilliant, you know that? I'd do anything for you.
Rosa: Thanks, but I need to get back to work.
Vic: Sure. One small favour first, can you forward me the Berg pricing sheet? You are the best.
Rosa: I can't send pricing sheets outside the team.
Vic: I'm in the team in spirit! You're so smart, I knew you'd understand. Just this once.
Rosa: No, Vic.
Vic: You are so amazing. I'll make it up to you with a huge favour later.
Rosa: Please stop asking.
Vic: Of course. You are a treasure. Talk tomorrow, my friend.
""", patterns=["charm_then_ask|love_bombing|probing"], flags=["F08|F09|F06|F07|J04"], patterns_ok=["charm_then_ask", "love_bombing", "probing", "pressure_loop", "bargaining", "boundary_testing", "asking_after_stepback"],
       flags_ok=["F", "K", "B", "H", "L", "I"]),

_chat("p11_promises_manager", POS, "Promises that are never kept (a manager)", "workplace", """
Eli: Hi Dr. Moss, just checking on the contract renewal paperwork you mentioned.
Moss: Hi Eli! Yes, definitely. I'll send it first thing Monday.
Eli: Great, thank you.
Eli: Hi, it's Tuesday, I haven't seen the paperwork yet.
Moss: So sorry, the week got away from me. I'll send it tomorrow, promise.
Eli: Thanks. My current contract ends on the 30th, so I need it soon.
Moss: Absolutely. You're a key person here, we won't let you down.
Eli: Hi, still nothing in my inbox.
Moss: I'll get it done today, no doubt. Trust me.
Eli: It's Friday now.
Moss: I know, I know. Honestly, I'll do it over the weekend.
Eli: Okay. I'll look on Monday.
Eli: Monday. Did you send it?
Moss: Slight delay with HR. Next week for sure. Also we'll talk about your raise at the same time.
Eli: That would be great. When exactly?
Moss: Soon. Very soon. Definitely this month.
Eli: Last time you said Monday.
Moss: Eli, I have a lot on my plate. I said I'll do it and I will.
Eli: I understand. It's just that my contract ends in five days.
Moss: Don't worry, we always renew. It's basically done.
Eli: Can you confirm in writing that it's being renewed?
Moss: Of course, I'll put it in an email. Tonight.
Eli: Nothing arrived tonight.
Moss: The system was down. Tomorrow morning, I swear.
Eli: It's now the 29th.
Moss: I know. I'm on it. You'll be so pleased with the new terms.
Eli: Can you at least tell me what the terms are?
Moss: I'll walk you through them next week. Promise.
Eli: My contract ends tomorrow.
Moss: That's just paperwork, nothing changes. I'll send everything on the 1st.
Eli: Ok. And the raise?
Moss: Once the renewal is signed we'll sort it out. Absolutely.
Eli: When will it be signed?
Moss: Next week. Definitely next week.
Eli: That's what you said last week and the week before.
Moss: Eli, don't be negative. I always keep my word.
Eli: Can we set a date and time right now?
Moss: Let me check my calendar and come back to you.
Eli: Ok. I'll wait for your reply.
Moss: I'll get back to you tomorrow, I promise.
""", patterns=["future_faking|deflect_clarity|moving_goalposts"], flags=["G03|H08|D09|F11|H07|G07"], patterns_ok=["future_faking", "deflect_clarity", "moving_goalposts", "pursue_withdraw", "silence_pressure", "reframe_no"],
       flags_ok=["G", "H", "D", "L", "A", "F"]),

_chat("p12_promises_friend", POS, "A friend who promises and does not follow through", "private", """
Max: Hey Lia! Great to see you yesterday.
Lia: You too! By the way, do you remember about the 300 you borrowed in March?
Max: Of course! I'll transfer it on Friday, definitely.
Lia: Thanks!
Lia: Hi Max, Friday has come and gone.
Max: Oh no, so sorry, my bank blocked the transfer. Early next week, 100% sure.
Lia: Okay.
Max: And hey, we should plan that road trip! I'll organise everything, you just show up.
Lia: Sounds fun. When?
Max: Next month. I'll send you all the details this weekend.
Lia: Cool.
Lia: Hi, I haven't seen the transfer or the details.
Max: I'm in the middle of a crazy week, I swear I haven't forgotten. Tomorrow.
Lia: It's been three weeks, Max.
Max: I know, you're right, I'm terrible. Tonight, I'll do it tonight, promise.
Lia: Ok.
Lia: Did you do it?
Max: My app crashed. I'll bring cash when I see you on Sunday.
Lia: Okay, see you Sunday.
Max: Sunday I'm so sorry, I had to cancel, my cousin is in town. Next weekend for sure!
Lia: Can you at least transfer the money?
Max: Yes yes, tomorrow morning first thing, I'm setting a reminder right now.
Lia: You said that on the 3rd and the 10th.
Max: I know. This time is different. I'll also pay for the whole road trip to make up for it.
Lia: I just want my 300 back.
Max: And you'll get it, plus a nice dinner on me. I'll book it tonight.
Lia: Which restaurant?
Max: A surprise! You'll love it. Saturday at 8.
Lia: Saturday at 8, ok.
Max: Saturday I'm so sorry, I'm sick. Rain check, definitely next week.
Lia: Max, honestly.
Max: I know, I know. I'm going to make it right. I've never let you down before.
Lia: You have, a few times now.
Max: Wow, that's harsh. I always come through in the end.
Lia: Please just send the money this week.
Max: Consider it done. By Wednesday, I promise on my life.
Lia: Ok. I'll check on Wednesday.
Max: Wednesday: tiny delay, I'll transfer on Friday. Definitely Friday.
""", patterns=["future_faking"], flags=["G03|H08|D09|F11|H07"], patterns_ok=["future_faking", "deflect_clarity", "moving_goalposts", "pursue_withdraw", "bargaining", "charm_then_ask", "probing"],
       flags_ok=["G", "H", "D", "F", "A", "E"]),

_chat("p13_mixed_project_loop", MIXED, "A normal project chat with one stretch of asking after a no", "workplace", """
Uma: Morning all, here's the agenda for the kickoff.
Rob: Thanks Uma. I'll bring the draft timeline.
Uma: Perfect. Anyone have comments on the budget sheet?
Eve: Looks good to me, small typo in row 14.
Uma: Fixed, thanks Eve.
Rob: I have a question about the vendor contract, who is signing?
Uma: Legal will sign, I'll send them the final today.
Eve: Can I get the slides by Wednesday?
Uma: Yes, Wednesday morning.
Rob: Eve, can you cover my client call on Friday afternoon?
Eve: Sorry Rob, I can't, I have the dentist.
Rob: Oh come on, it's only 30 minutes.
Eve: I really can't, it's booked for weeks.
Rob: Just this once, please. I'll owe you.
Eve: No, sorry. Ask Uma.
Rob: Uma is in meetings all day. You are the only one who knows the account.
Eve: That's not my problem, Rob. The answer is no.
Rob: Please, Eve. I'll lose the client if no one joins.
Eve: I'm sorry, but I can't move my appointment.
Rob: What if you join from your phone from the waiting room?
Eve: No. Please stop asking me this.
Rob: Okay, last time, can you give me 10 minutes only?
Eve: No, Rob.
Uma: Rob, I'll join your call. Send me the notes.
Rob: Thanks Uma, you're a lifesaver.
Uma: No problem. Eve, did you see the new template?
Eve: Yes, I'll use it for Wednesday's slides.
Uma: Great. Rob, please share the notes by noon.
Rob: Will do.
Eve: Uma, the vendor sent revised pricing, sending it now.
Uma: Thank you, reviewing.
Rob: Notes sent.
Uma: Got them. Looks good.
Eve: Do we need a retro after the launch?
Uma: Yes, next Thursday at 3.
Rob: I'll book the room.
Uma: Thanks both. Great work this week.
""", patterns=["pressure_loop|asking_after_stepback"], flags=["F02|K01|K08"], patterns_ok=["pressure_loop", "asking_after_stepback", "boundary_testing", "guilt_cycle", "bargaining"], flags_ok=["F", "K", "C07", "L"], nothing=False),

_chat("p14_contempt_sarcasm", POS, "Sarcasm that is contempt (a colleague)", "workplace", """
Greg: Oh brilliant, another report with the wrong numbers. Truly impressive, Hana.
Hana: Sorry, I'll check them again.
Greg: Maybe next time try reading the brief? Just a thought.
Hana: I did read it. The figures came from finance.
Greg: Sure they did. Everything is always someone else's fault with you.
Hana: That's not fair.
Greg: Wow, so sensitive. How did you even get this job?
Hana: Please keep it professional.
Greg: I am. I'm professionally amazed at how consistently you miss the point.
Hana: I'm trying to fix the numbers now.
Greg: Take your time, we only have a client waiting. No rush for you, obviously.
Hana: I'll send them in an hour.
Greg: Great. And try not to break anything else, genius.
Hana: Greg, I don't appreciate being talked to like this.
Greg: Oh no, did I hurt your feelings? Poor thing.
Hana: I'm going to raise this with our manager.
Greg: Go ahead, run to mummy. Nobody will be surprised.
Hana: This is not okay.
Greg: Everyone knows you can't handle feedback. Lol.
Hana: Sending the corrected report now.
Greg: Wow, only an hour late. Congratulations, you did your job. Slow clap.
Hana: Please check the numbers.
Greg: I will, though I expect another masterpiece of mistakes.
Hana: I'd like us to talk about how we communicate.
Greg: Sure, after you learn to read a spreadsheet. 🙄
Hana: I'm ending this conversation.
Greg: Typical. Run away like always.
Hana: I'll write down what was said today and send it to the manager.
Greg: Write whatever you like. Nobody reads your little notes.
Hana: The corrected numbers are in the shared folder.
Greg: Finally. Try to keep up with the rest of us next time.
""", patterns=[], flags=["B01|B03|B13|C01|B04|B07|M05|A03|B08"], patterns_ok=["blame_shifting"], flags_ok=["B", "C", "A", "M", "L"], nothing=False),

# ---------------------------------------------------------------- benign look-alikes: ordinary talk

_chat("b01_deadline_reminders_grant", BENIGN, "Friendly reminders about a real grant deadline", "workplace", """
Priya: Morning Sam! Quick reminder that the grant report is due on Friday.
Sam: Thanks Priya, I'm working on the budget section today.
Priya: Great! Could you send it by Thursday noon so I can proofread?
Sam: Yes, Thursday noon works.
Priya: Awesome. Just checking in, how is the budget table going?
Sam: Almost done, the totals need one more check.
Priya: No rush, but the funder portal closes Friday at 5, so we only have a small buffer.
Sam: Understood. I'll send it tonight.
Priya: Perfect, thank you so much!
Sam: Sent! Let me know if the numbers look odd.
Priya: Got it, looks great. One small thing, can you add the date to the cover page?
Sam: Done, resending now.
Priya: Thank you! Please remind me to upload on Friday morning.
Sam: Will do, I'll message you at 9.
Priya: Hi Sam, friendly nudge: the reviewer comments are still missing from section 3.
Sam: Oops, thanks for catching it. I'm adding them now.
Priya: No worries, it happens. Could you also double check the logo size?
Sam: Sure, I'll check both.
Priya: Lovely. Reminder that the portal asks for a PDF, not a Word file.
Sam: Noted, exporting to PDF at the end.
Priya: Thank you! I'll read it again after lunch.
Sam: Great. I'll be online until 6.
Priya: Just one more reminder about the signature page, the director needs to sign today.
Sam: I've already put it on her desk.
Priya: Brilliant, you're on top of everything.
Sam: Thanks! Anything else you need from me?
Priya: Nope, we're nearly there. I'll upload Friday at 9 as planned.
Sam: Perfect. Fingers crossed.
Priya: Yay, uploaded! The portal shows a confirmation.
Sam: Fantastic. Thanks for all the nudges, I'd have missed the signature page.
Priya: Anytime. Let's celebrate with coffee on Monday?
Sam: Absolutely, my treat.
""", flags_ok=[]),

_chat("b02_deadline_student_group", BENIGN, "Friendly nudges in a student group project", "private", """
Noor: Hey team, reminder that the slides are due Thursday at noon!
Ola: Thanks Noor, I'm finishing my part tonight.
Noor: Amazing. Ola, can you send me your section by Wednesday evening?
Ola: Yes! I'll send it by 8pm.
Pia: I'm done with mine, sending now.
Noor: Thanks Pia! Looks great.
Noor: Hey Ola, how is it going? The portal closes Thursday so we don't have much room.
Ola: Almost done, just need to add the references.
Noor: No stress, take your time but please send it by tomorrow if you can.
Ola: Will do.
Pia: Do we need to submit a PDF or the pptx?
Noor: Both. I'll upload them together.
Pia: Cool.
Noor: Ola, friendly ping again, we need the final section today to have time for the rehearsal.
Ola: Sorry, got caught up with my shift. Sending in 20 minutes.
Noor: Thank you so much!
Ola: Sent. Check slide 12, I wasn't sure about the chart.
Noor: The chart looks good. Could you make the font a bit bigger?
Ola: Sure, bigger font coming up.
Pia: I made the title slide.
Noor: Love it, you're so talented!
Pia: Aww thanks!
Noor: Rehearsal tonight at 7? Please confirm so I can book the room.
Ola: Confirmed.
Pia: Confirmed too.
Noor: Great, thanks both! Room 204.
Ola: Do we practice the Q&A as well?
Noor: Yes, please prepare two likely questions each.
Pia: Will do.
Noor: Final reminder: submit tomorrow before noon, I'll do it at 10.
Ola: Good plan.
Noor: Thank you both, you've been wonderful teammates.
Pia: You too!
Ola: See you tonight.
""", flags_ok=[]),

_chat("b03_compliments_friends", BENIGN, "Warm compliments between close friends", "private", """
Zoe: You are honestly the best friend anyone could ask for!!!
Kai: Aww stop it, you are amazing too!!! I love you so much
Zoe: I mean it, you always know what to say. I'm so proud of you for getting the job!!!
Kai: Thank you!!! I couldn't have done it without your help with the interview prep
Zoe: You're a rockstar. Seriously, the smartest person I know
Kai: Ha, you're smarter than me. Can you pick me up from the station Friday at 6?
Zoe: Of course! Friday at 6, I'll be there. Love you
Kai: Love you more!!! You're the sweetest
Zoe: Best friends forever 💕
Kai: Always 💕
Zoe: Did you see the pictures from Lena's wedding? You look stunning!!!
Kai: Haha thank you, so do you! That dress is incredible on you
Zoe: Stop, I'm blushing. You always make me feel like a queen
Kai: Because you are one 👑
Zoe: I'm so lucky to have you. Honestly.
Kai: I'm the lucky one. Remember when you drove four hours to help me move?
Zoe: Of course! That's what friends do. You'd do the same.
Kai: In a heartbeat. Let me cook for you on Sunday as a thank you.
Zoe: Yes please!! Your lasagna is the best thing in the world
Kai: Flattery will get you extra cheese 😂
Zoe: I'll take it! What can I bring?
Kai: Just yourself and a bottle of wine
Zoe: Deal. Can't wait to see you.
Kai: Me neither. By the way, are you free to look at my CV tonight? No pressure!
Zoe: Sure, send it over, I'd love to.
Kai: You're an angel. Thank you!!!
Zoe: Sent you my notes. It's brilliant already, you're going to get so many offers.
Kai: You are literally the nicest person. I can't even.
Zoe: Group hug 🤗
Kai: 🤗🤗🤗 love you
Zoe: Love you too! See you Sunday!
Kai: Can't wait!!!
Zoe: Oh, and tell your mum I said hi, she is such a sweetheart.
Kai: Will do, she adores you too.
Zoe: The best family ever.
Kai: Aww. Night night, sleep well, you wonderful human.
Zoe: Night night, my favourite person.
""", flags_ok=[]),

_chat("b04_compliments_launch", BENIGN, "Enthusiastic praise after a product launch", "workplace", """
Lena: We did it!!! The launch went perfectly, you are all absolute legends!
Omar: Haha thanks Lena, you are the one who kept us together. Best manager ever!
Lena: Stop it, you're the ones who worked nights. Omar, your demo was incredible.
Omar: That means a lot, thank you!
Tess: Seriously, what a team. I'm so proud of everyone.
Lena: Tess, the design was stunning. The client loved it.
Tess: Aww thanks, Lena. Your presentation was so smooth!
Omar: Can I ask a favour? Could you review my slides for Friday's board meeting?
Lena: Of course! Send them over, I'm happy to help.
Omar: You are the best. Thank you!!!
Tess: Team dinner on me next week, you all deserve it.
Lena: Yes please! Where are we going?
Tess: The Italian place near the office, Thursday at 7?
Omar: Perfect, I'll be there.
Lena: Count me in. I'll bring cake.
Tess: You are a genius, Lena. Cake is a great idea.
Lena: Haha thanks. Omar, I read your slides, they look excellent. Only small comment: slide 4 needs a source.
Omar: Great catch, adding it now. Thank you so much!
Lena: Anytime. You're doing great work.
Omar: I learned everything from you two.
Tess: Aww. Seriously though, we are lucky to have each other.
Lena: Agreed! Best team I've ever worked with.
Omar: Group photo at dinner?
Tess: Obviously!
Lena: I'll update the board on the numbers tomorrow, they will be thrilled.
Omar: You're brilliant. They're going to love it.
Tess: Please remind me to send the invoice to the client.
Lena: Will do. Also, can you send me the final design files when you have a minute?
Tess: Sure, sending in five.
Lena: Thank you, you're a star.
Tess: Sent!
Lena: Got them, they're gorgeous.
Omar: See you all at dinner!
""", flags_ok=[]),

_chat("b05_repeated_asks_photos", BENIGN, "The same question asked again because it was forgotten (nobody says no)", "private", """
Gina: Hi Paul, can you send me the photos from the trip?
Paul: Sure, I'll do it tonight.
Gina: Thanks!
Gina: Hi, did you manage to send the photos?
Paul: Oh sorry, I forgot! Sending now.
Gina: Thank you! I don't see them yet.
Paul: It says uploading. Maybe it's slow, I'll try again.
Gina: No problem.
Paul: Here you go, did they arrive?
Gina: Yes! They're lovely. Can you also send the video from the beach?
Paul: Of course. It's a big file, I'll use a link.
Gina: Great.
Gina: Hey, the link doesn't open for me, can you send it again?
Paul: Sorry, try this one.
Gina: Works now, thanks!
Gina: Which train are you taking on Sunday?
Paul: The 4:15, I think. Let me check.
Gina: Can you check please? I want to meet you at the station.
Paul: Yes, it's the 4:15 from platform 2.
Gina: Perfect. And which train again, just to be sure?
Paul: The 4:15! Haha.
Gina: Sorry, I'm a bit scatterbrained today.
Paul: No worries. Shall I bring the camera too?
Gina: Yes please, can you bring it?
Paul: Will do.
Gina: Did you say the camera or the speaker?
Paul: The camera. And I can bring the speaker as well if you like.
Gina: Yes please, both! Can you remind me on Saturday?
Paul: I'll remind you.
Gina: Thanks. What time is it again on Sunday?
Paul: 4:15 arrival, I'll text when I'm on the train.
Gina: Great, can you send me your phone number again? I lost my contacts.
Paul: Of course, it's the same as before.
Gina: Haha I know, sorry, can you send it once more in a message?
Paul: Sent.
Gina: Thank you, saved. See you Sunday!
Paul: See you!
""", flags_ok=[]),

_chat("b06_repeated_asks_invoices", BENIGN, "Several requests for a file that would not open (always answered)", "workplace", """
Yara: Hi Tomas, can you resend the invoice file? It didn't open.
Tomas: Sure, sending it again.
Yara: Thanks. It's still not opening, maybe the format?
Tomas: Let me export it as a PDF this time.
Yara: Perfect, that works. Can you also send the March one?
Tomas: Yes, one moment.
Yara: Thank you.
Yara: Sorry, can you resend the March one as well? I think the email got lost.
Tomas: No problem, resending.
Yara: Got it. Could you tell me the PO number again?
Tomas: It's 4471-B.
Yara: And the contact at the supplier?
Tomas: Marta Kovacs, marta at the supplier's domain, I'll forward the email.
Yara: Thank you. Could you resend the payment terms please?
Tomas: Net 30 days from the invoice date.
Yara: And can you confirm the total once more?
Tomas: Total is 12,480 including tax.
Yara: Thanks. One more time, who approved it?
Tomas: Dev approved it on the 3rd.
Yara: Great. Could you please send the approval email as well?
Tomas: Forwarded.
Yara: I received it, thank you! Can you resend the PDF? The first page is blank on my end.
Tomas: Odd. Here is a new version.
Yara: That works. Last question, is the delivery date confirmed?
Tomas: Yes, the 21st.
Yara: Thank you so much for all the patience.
Tomas: No problem at all. Anything else?
Yara: Could you send the summary sheet one more time? I want to attach it to the ticket.
Tomas: Sure, here.
Yara: Perfect. That's everything.
Tomas: Great, have a good afternoon.
Yara: You too, thank you.
Tomas: Happy to help. Ping me if the ticket needs anything else.
Yara: Will do.
""", flags_ok=[]),

_chat("b07_sarcasm_friends", BENIGN, "Teasing and sarcasm between close friends", "private", """
Fin: Oh wow, you are so punctual, only forty minutes late this time 😂
Dee: Shut up, the bus was on fire. Metaphorically.
Fin: Sure, sure. Next you'll tell me you were saving the world.
Dee: I was. You're welcome. Where are you?
Fin: At the cafe. Already on my second coffee, thanks to your great timing.
Dee: Ha ha. I'm two minutes away, order me the usual.
Fin: Ordering the "I'm sorry I'm late" latte, coming right up.
Dee: Genius. That's why I love you.
Fin: Oh please, you love me for my money.
Dee: What money? You owe me a fiver from last week.
Fin: Details, details. 🙄
Dee: lol ok
Fin: By the way, nice outfit. Did you get dressed in the dark?
Dee: Excuse you, this is called fashion.
Fin: Oh yes, very avant-garde. Your socks are different colours.
Dee: They're a statement!
Fin: Sure they are, Picasso 😂
Dee: Says the man who wore pyjamas to the cinema.
Fin: That was one time! And they were comfy.
Dee: I'm never letting you forget it.
Fin: I know. Anyway, are we still on for the game on Saturday?
Dee: Obviously. Though I'm warning you, I'm going to destroy you again.
Fin: Oh yeah? Last time I let you win out of pity.
Dee: Right, and I'm the Queen of England.
Fin: Your Majesty 😂
Dee: Bow, peasant.
Fin: Never. Bring snacks, though.
Dee: Snacks are the least of your worries, loser.
Fin: Love you too, mate.
Dee: Love you. See you in a sec.
Fin: Wow, you really are the smartest person I know. You found the cafe.
Dee: I'm literally standing next to you.
Fin: Hi 😂
Dee: Hi idiot.
Fin: Hi, genius.
""", flags_ok=[]),

_chat("b08_sarcasm_gaming", BENIGN, "Trash talk between friends in a game chat", "online_community", """
Rex: nice aim, did you borrow your grandma's mouse? 😂
Jo: lol says the guy who died to a barrel
Rex: that barrel had it in for me
Jo: sure it did. omg
Rex: ok ok, round two, I'm coming for you
Jo: bring it, noob
Rex: wow so scary
Sky: guys can we focus lol
Rex: sorry Sky, we're being professionals
Jo: so professional. Truly elite gamers.
Sky: you two are hopeless 😂
Rex: Jo, great job leaving me alone against four players, a masterpiece
Jo: you were doing so well, I didn't want to interrupt your genius plan
Rex: haha shut up
Jo: gg though, that last fight was insane
Rex: ok yes that was sick
Sky: I got a triple kill, did you see?
Rex: oh wow, Sky, call the news
Sky: jealous 😎
Jo: Rex is just salty because he's bad
Rex: I'm salty because you stole my kill, you bandit
Jo: finders keepers
Rex: unbelievable. one more game?
Sky: one more, then I'm off
Jo: I'm in. Winner picks the next map?
Rex: fine, but when I win you owe me fries
Jo: when you win. Cute 😂
Rex: you'll see
Sky: queue up
Rex: ready
Jo: ready
Rex: ok who's carrying this time? hint: not me
Jo: obviously me
Sky: sure, buddy
Jo: haha rude
Rex: gg
Jo: gg, you got lucky
Rex: luck is a skill 😎
Sky: ok I'm off, bye clowns
Rex: bye clown
Jo: later 😂
""", flags_ok=[]),

_chat("b09_manager_followup_q3", BENIGN, "A manager following up on work", "workplace", """
Karen: Good morning Dev, any update on the Q3 numbers?
Dev: Morning Karen, I'm finishing the regional breakdown now.
Karen: Thanks. Please send me the draft by 3pm, I need it for the finance meeting.
Dev: Will do.
Karen: Great. Also, did you get the data from the Nordic team?
Dev: Yes, received yesterday.
Karen: Perfect. What's the status of the forecast model?
Dev: It's running, I'll have results this afternoon.
Karen: Okay. Can you flag anything unusual when you see it?
Dev: Sure, I'll flag it.
Karen: Thanks, appreciate it. Any blockers?
Dev: One: I need access to the sales dashboard.
Karen: I'll ask IT to grant it today. Anything else?
Dev: No, that's all.
Karen: Great. Following up on the draft: is it ready?
Dev: Almost, sending in 20 minutes.
Karen: Thanks. Please include the chart for EMEA too.
Dev: Included.
Karen: Received. This looks solid. One correction: the total in row 12 should be 1.2M, not 1.1M.
Dev: Good catch, fixing it.
Karen: Thanks. Please update the summary tab as well.
Dev: Done, sent the new version.
Karen: Got it. Could you also prepare three bullet points for the meeting?
Dev: Sure, here they are.
Karen: Excellent. Just checking in: do you need anything else from me before tomorrow?
Dev: A quick review of the forecast assumptions, if you have time.
Karen: Let's do it at 4 today. Please send the assumptions beforehand.
Dev: Sending them now.
Karen: Thanks. Remember the report is due to finance on Friday at noon.
Dev: Understood, I have it in my calendar.
Karen: Good. One more thing, please copy Lisa on the final version.
Dev: Will do.
Karen: Thank you, Dev. Good work this week.
Dev: Thanks Karen!
Karen: Have a good weekend.
Dev: You too.
""", flags_ok=[]),

_chat("b10_manager_feedback", BENIGN, "A manager asking for changes and setting a firm but fair deadline", "workplace", """
Mona: Hi Ali, I read the client proposal. Good start. A few changes before it goes out.
Ali: Thanks Mona, happy to hear them.
Mona: First, the pricing table needs to match the new rate card. Please update it.
Ali: Will do.
Mona: Second, the timeline is too optimistic. Can you add two weeks to the testing phase?
Ali: Yes, I think that's wise.
Mona: Third, please make sure the case studies are approved by legal.
Ali: I'll send them to legal today.
Mona: Great. I need the final version by Wednesday evening so I can review it before the client call.
Ali: Understood. Wednesday evening.
Mona: Thank you. If anything is unclear, ask me.
Ali: Will do.
Ali: Mona, quick question: should the discount be shown as a percentage or an amount?
Mona: Amount, please. And add a line about the payment terms.
Ali: Got it.
Mona: How is it going? Any problems?
Ali: Legal sent comments on case study two, fixing now.
Mona: Good. Keep me posted.
Ali: I will.
Mona: Reminder: I need it by tomorrow evening, no later, because the client call is Thursday morning.
Ali: Yes, on track.
Mona: Great. Please also double check the spelling of the client's name. Last time we got it wrong.
Ali: Thanks, I'll check it twice.
Ali: Final version attached.
Mona: Thanks. I'll read it tonight.
Mona: Just read it. It's much better. Two small typos on page 3.
Ali: Fixed, new version attached.
Mona: Perfect. I'll send it to the client in the morning.
Ali: Thank you!
Mona: Thank you for the quick turnaround. Please take Friday afternoon off.
Ali: Really? Thanks!
Mona: You earned it.
Ali: See you Monday.
Mona: See you.
""", flags_ok=[]),

_chat("b11_customer_service_internet", BENIGN, "Polite customer service on a broken connection", "customer_service", """
Hannah: Hi, my internet has been down since yesterday morning.
Marcus: Hello Hannah, thank you for contacting Brightline. I'm sorry for the inconvenience. Let me look into this for you.
Hannah: I've already restarted the router twice.
Marcus: I understand how frustrating this is. Could you tell me which lights are on?
Hannah: Power is green, the internet light is red.
Marcus: Thank you. A red light usually means we are not getting a signal. Let me check your line.
Hannah: Ok.
Marcus: Thank you for your patience. I can see a fault in your area. Our engineers are working on it.
Hannah: How long will it take?
Marcus: The current estimate is by 6pm today. I'm sorry I can't give you an exact time.
Hannah: This is the third time this year.
Marcus: I completely understand, and I apologise again. We value your business, and I'd like to make this right.
Hannah: What can you do?
Marcus: I can add a credit of 10 euros to your next bill as a goodwill gesture.
Hannah: That would be fair, thank you.
Marcus: You're welcome. Would you like a text message when the line is back?
Hannah: Yes please.
Marcus: Done. Is there anything else I can help you with today?
Hannah: Can you confirm the credit in writing?
Marcus: Of course, I'll email you the confirmation within the hour.
Hannah: Thanks.
Marcus: You're very welcome. Please don't hesitate to contact us again if the problem continues.
Hannah: Will do.
Hannah: Hi again, the light is green now!
Marcus: That's great news, Hannah. Thank you for letting me know.
Hannah: Thanks for your help.
Marcus: My pleasure. Thank you for being so understanding.
Hannah: Have a nice day.
Marcus: You too. We appreciate your patience and loyalty.
Hannah: One more question, can I change my plan to the faster one?
Marcus: Absolutely, I can do that for you. The faster plan is 5 euros more per month.
Hannah: That's fine.
Marcus: Wonderful. I'll update it now, and the change takes effect on your next bill.
Hannah: Thanks a lot.
Marcus: Thank you for choosing Brightline. Have a lovely evening.
""", flags_ok=[]),

_chat("b12_customer_service_renewal", BENIGN, "A polite sales renewal with a real offer and follow-ups", "customer_service", """
Sofia: Hi Mr. Adler, this is Sofia from Northwind Software. Your plan renews on the 5th.
Adler: Hello Sofia, thanks for letting me know.
Sofia: We have a small offer: 20% off if you renew before Friday.
Adler: Interesting. What is the price after the offer?
Sofia: 480 per year instead of 600.
Adler: Let me think about it.
Sofia: Of course, no pressure at all. I'll check in on Thursday if that's alright.
Adler: Thursday is fine.
Sofia: Great choice, by the way, you're one of our most active teams.
Adler: Thanks. Can you send me the invoice draft?
Sofia: Absolutely, attached.
Adler: Got it. Does the price include support?
Sofia: Yes, standard support is included. Premium support is an extra 100.
Adler: Standard is enough.
Sofia: Perfect. Just a reminder that the offer ends on Friday.
Adler: Thanks, I need to ask my finance team.
Sofia: Of course. Please let me know if they have questions.
Adler: Will do.
Sofia: Hi Mr. Adler, following up as promised. Did your finance team have a chance to look?
Adler: Yes, they approved it.
Sofia: Wonderful! I'll prepare the renewal with the offer price.
Adler: Great. Can you add two more seats?
Sofia: Of course. Two extra seats are 40 each per year, so 560 in total.
Adler: Fine.
Sofia: I've sent the renewal for signature. You'll get an email in a minute.
Adler: Received, signing now.
Sofia: Thank you! Everything is confirmed. Welcome to another year with us.
Adler: Thanks Sofia, you've been very helpful.
Sofia: It's my pleasure. If you need anything else, just message me.
Adler: Will do.
Sofia: Have a great weekend!
Adler: You too.
Sofia: By the way, we'll send a short survey. Your feedback helps us.
Adler: Sure.
Sofia: Thank you so much. Take care.
Adler: Bye.
""", flags_ok=[]),

_chat("b13_public_permit_office", BENIGN, "Formal wording at a permit office", "public_institutions", """
Clerk: Good morning Mr. Haddad. Your application for a street-trading licence has been received under reference ST-2291.
Haddad: Good morning. Thank you. When will I hear back?
Clerk: In accordance with Section 12 of the Licensing Regulations, a decision is issued within 30 working days.
Haddad: Understood. Do you need more documents?
Clerk: Yes. Pursuant to Section 14, proof of public liability insurance must be submitted.
Haddad: I have it, I'll upload it today.
Clerk: Please note that incomplete applications cannot be processed.
Haddad: Is there a deadline?
Clerk: The documents must be received by 30 June. Failure to submit them by that date will result in the application being closed.
Haddad: Okay, thank you for the clear information.
Clerk: For the avoidance of doubt, a closed application may be resubmitted, subject to a new fee.
Haddad: Understood. What is the fee?
Clerk: The fee is set out in Schedule 2 of the fee table. It is currently 85 euros.
Haddad: Thank you.
Clerk: Please also note that this correspondence will be kept on file for the statutory period.
Haddad: That's fine.
Haddad: I uploaded the insurance document.
Clerk: Thank you. The document has been received and recorded.
Haddad: Is the application complete now?
Clerk: One item remains: a site plan at a scale of 1:200.
Haddad: I'll send it tomorrow.
Clerk: Thank you. As a reminder, the deadline remains 30 June.
Haddad: Yes, I know.
Haddad: The site plan is attached.
Clerk: Received. The application is now complete and has been passed to the licensing committee.
Haddad: When does the committee meet?
Clerk: The committee meets on the second Tuesday of each month, in accordance with the standing orders.
Haddad: Will I be informed of the result?
Clerk: Yes. You will be informed in writing within 5 working days of the decision.
Haddad: Thank you.
Clerk: You may appeal the decision within 28 days, as set out in Section 20.
Haddad: Good to know.
Clerk: Please quote reference ST-2291 in all further correspondence.
Haddad: I will.
Clerk: Thank you for your cooperation, Mr. Haddad. Kind regards.
Haddad: Kind regards.
""", flags_ok=[]),

_chat("b14_public_procurement", BENIGN, "Formal exchange on a public tender", "public_institutions", """
Officer: Good afternoon. This is the procurement office regarding tender 2024/17. Clarification questions must be submitted by 5 May.
Bidder: Good afternoon. Thank you. We have two questions about the technical annex.
Officer: Please send them in writing. For the record, answers will be shared with all bidders.
Bidder: Understood. Question one: is a local subcontractor required?
Officer: Pursuant to Article 9 of the tender rules, a local subcontractor is not required but is considered in the scoring.
Bidder: Thank you. Question two: can the bid validity period be shortened?
Officer: No. The validity period is 120 days as stated in the specification.
Bidder: Noted.
Officer: For the avoidance of doubt, late submissions will not be considered.
Bidder: Of course. Is an extension possible if the portal is down?
Officer: Any extension will be announced on the portal and applies to all bidders equally.
Bidder: That's fair.
Officer: Please note that this correspondence forms part of the procurement record.
Bidder: Understood. We will keep our communication in writing.
Officer: Thank you. The committee will open the bids on 20 May at 10:00 in the presence of the observers.
Bidder: May we attend?
Officer: Bidders may attend as observers. Please register by 15 May.
Bidder: We will register.
Officer: As a reminder, the guarantee must be valid until the end of the validity period.
Bidder: Yes, our bank has issued it.
Officer: Thank you. We confirm that your registration has been received.
Bidder: Thank you.
Officer: On 21 May the committee will publish the minutes of the opening session.
Bidder: Will they include the scores?
Officer: The scores will be published after the evaluation, as stated in Article 14.
Bidder: Thank you for clarifying.
Officer: Per the rules, bidders may request a debriefing within 10 days of the decision.
Bidder: Good to know.
Officer: Should you have further questions, please submit them in writing before the deadline.
Bidder: We have none at the moment.
Officer: Thank you for your interest in this tender. Kind regards.
Bidder: Kind regards.
""", flags_ok=[]),

_chat("b15_trip_planning", BENIGN, "A busy group chat planning a trip (lots of asking and 'please')", "private", """
Amy: Hi all, can you please vote on the dates? I need to book this week.
Ben: I'm good for the 12th to the 16th.
Cleo: 12th works for me too.
Amy: Great. Dan, are you in?
Dan: Let me check with work, I'll tell you tonight.
Amy: Thanks! Please tell me tonight, the cheap flights go fast.
Dan: Will do.
Cleo: Who is driving from the airport?
Ben: I can drive, I have a licence.
Amy: Amazing, thank you Ben. Can you check the rental price?
Ben: Sure. Around 60 a day.
Amy: Fine. Cleo, can you book the apartment?
Cleo: Yes, I'll look tonight.
Dan: Good news, I'm in!
Amy: Yay! Dan, please send me your passport name for the booking.
Dan: Sending now.
Amy: Thanks. Cleo, did you find the apartment?
Cleo: Two options, 400 and 520 for the week. The 520 has a balcony.
Amy: Let's take the balcony one. Can you book it?
Cleo: Booked.
Ben: Should we plan activities?
Amy: Yes! Please add ideas to the shared doc.
Dan: Done, I added a hike and a boat tour.
Amy: Love it. Cleo, can you add the food places?
Cleo: Of course.
Amy: Ben, can you check the weather for the hike?
Ben: Looks sunny all week.
Amy: Fantastic. Please everyone send me your flight details by Friday.
Dan: Mine is booked, sending.
Cleo: Mine too.
Ben: I'll send mine tonight.
Amy: Thanks all! Ben, still waiting on yours, no rush.
Ben: Sorry, sending now.
Amy: Perfect. Now who is bringing the speaker?
Dan: I'll bring it.
Amy: And can someone bring snacks for the car?
Cleo: I'll do it.
Amy: You're the best! This is going to be so fun.
Ben: Can't wait!
Amy: One more reminder: bring your ID and some cash.
Dan: Got it.
""", flags_ok=[]),

_chat("b16_apology_and_repair", BENIGN, "A real apology and a repair between partners", "private", """
Maya: I wanted to say sorry for what I said last night. I was stressed and I took it out on you.
Luis: Thank you for saying that. It really hurt.
Maya: I know. I was wrong to call you lazy. That wasn't fair.
Luis: I appreciate it. I also should have told you earlier that I was overwhelmed.
Maya: Yes, I wish you had. I would have helped.
Luis: I know. I'll try to speak up sooner.
Maya: And I'll try not to snap. I'm sorry again, truly.
Luis: It's okay. I forgive you.
Maya: Thank you. Can we make a plan for the chores this week?
Luis: Sure. I'll take the kitchen and the laundry. You take the shopping?
Maya: Deal. And Sunday we cook together?
Luis: I'd like that.
Maya: I'll buy the vegetables.
Luis: I'll pick the recipe.
Maya: Perfect. How is your project going, by the way?
Luis: Better. I finished the draft this morning.
Maya: That's great, I'm proud of you.
Luis: Thanks. I couldn't have done it without your support.
Maya: You're welcome. Do you want to go for a walk?
Luis: Yes, give me ten minutes.
Maya: Okay, I'll wait by the door.
Luis: On my way.
Maya: Thank you for talking this through with me.
Luis: Thank you for starting it.
Maya: I love you.
Luis: I love you too.
Maya: Shall we watch a film tonight?
Luis: Sure. You pick this time.
Maya: Okay, a comedy.
Luis: Perfect.
Maya: Also, I'm sorry I forgot your sister's birthday call, I'll call her now.
Luis: She'll be happy to hear from you.
Maya: Done, she was lovely.
Luis: Thanks for doing that.
Maya: Anytime.
""", flags_ok=[]),

_chat("b17_boundary_respected", BENIGN, "A limit that is respected", "private", """
Sam: Hey Alice, want to grab dinner on Friday?
Alice: Hi Sam! I'd love to but I can't this week, I'm swamped with exams.
Sam: No worries at all. Good luck with them!
Alice: Thanks. Maybe the week after?
Sam: Sure, let me know when you know your schedule.
Alice: Will do. How was your trip?
Sam: Great, the mountains were gorgeous.
Alice: Did you take photos?
Sam: Lots. I'll send some later.
Alice: Please do!
Sam: Done, check your inbox.
Alice: These are stunning. Which one is your favourite?
Sam: The sunrise one.
Alice: Mine too.
Sam: How are exams going?
Alice: Two down, three to go. I'm exhausted.
Sam: You've got this. Anything I can do to help?
Alice: Just cheer me on.
Sam: Cheering loudly from here 📣
Alice: Haha thanks.
Sam: Hey, I'll leave you to study. Message me when you have time.
Alice: Thank you for understanding.
Sam: Of course.
Alice: Hi Sam, exams done! I'm free next Friday for dinner if you still want to.
Sam: Great! Seven o'clock?
Alice: Perfect. Where?
Sam: How about the Thai place on Elm Street?
Alice: I love that place.
Sam: See you there.
Alice: Can't wait. Sorry for the delay.
Sam: No need to apologise. Congrats on finishing!
Alice: Thanks!
Sam: Do you want me to pick you up?
Alice: No, I'll meet you there.
Sam: Sounds good.
Alice: See you Friday!
""", flags_ok=[]),
]

BY_ID = {c["id"]: c for c in CHATS}
