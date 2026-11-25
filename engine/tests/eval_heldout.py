"""A second SYNTHETIC labelled set (made-up chats, made-up names, no real person or conversation), written to be HELD OUT: it was written before any tuning of the thresholds, the prompts or the checks, and
it was not run through the tool until the tuning was finished. It has the same format and the same labelling rules as `eval_set.py` (read its text first). Five chats where a pattern is really there,
five look-alikes that are ordinary talk.

The labels are one person's judgement on a SMALL set. They are not proven. Numbers on this set are the fairest ones in the precision section of the README, but once they have been looked at and used to
change anything they are no longer held out. `tests/eval_precision.py --set heldout` runs it."""
from __future__ import annotations

from eval_set import POS, BENIGN, _chat

HELDOUT: list[dict] = [

# ---------------------------------------------------------------- positives

_chat("h01_collections_pressure", POS, "A collections call that pushes past every no", "customer_service", """
Dale: Good afternoon Ms. Okoye, this is Dale from Brightline Collections about your overdue balance of $640.
Okoye: Hello. I know about it. I can't pay anything this month, I lost hours at work.
Dale: I understand. Can you make a payment of $640 today then?
Okoye: No, I said I can't pay this month.
Dale: Even half? $320 today would stop the late fees.
Okoye: I can't do half either. Please give me until the end of next month.
Dale: Next month is too late. The account goes to the next stage this week. Can you pay $320 now by card?
Okoye: No. I am asking for more time, not to pay right now.
Dale: I can only offer you a way to pay today. What about $200?
Okoye: I don't have it. Please stop asking me for money today.
Dale: Ms. Okoye, if you don't pay today your credit file will be affected. Do you want that?
Okoye: Are you threatening me? I told you my situation.
Dale: I'm only explaining the consequences. Can you borrow it from a family member?
Okoye: No. I'm not going to ask my family.
Dale: Surely someone can help you. Just $100 right now, and I will hold the account.
Okoye: I said no. I will call the office myself on Monday.
Dale: Monday is too late. Let's just do $100 now, it takes two minutes.
Okoye: Please stop. I'm ending this call.
Dale: Before you go, one more thing, what card do you have in your purse?
Okoye: I'm not giving you my card details. Goodbye.
Dale: Ms. Okoye? Hello? Are you there?
Dale: I'm sending you a payment link, please just open it.
Dale: Please answer, this is the last chance to fix it today.
Dale: I called again, no answer. I'll call tomorrow morning and the day after.
Okoye: Please do not call me again. Send everything in writing.
Dale: I will send it, but if you don't pay by tomorrow I will have to escalate it.
Okoye: Escalate then. I will not be pushed to pay today.
Dale: You're making this harder for yourself. Just $50 and I can close this today.
Okoye: Written notice only. This is the third time I have said no.
Dale: What if I cut the fee? Then can you pay $50?
Okoye: No.
Dale: Please, I'm trying to help you here. Think about it tonight.
Okoye: My answer won't change tonight.
Dale: I'll call you at 9 tomorrow to ask again.
Okoye: Do not call. I'll report this conversation.
Dale: There's no need for that. Just tell me you'll pay something this week.
""", patterns=["pressure_loop|asking_after_stepback|bargaining"], flags=["F02|K01|K08|F03"], patterns_ok=["pressure_loop", "asking_after_stepback", "bargaining", "boundary_testing", "reframe_no", "guilt_cycle", "charm_then_ask"],
       flags_ok=["F", "K", "L", "N", "I"], split="heldout"),

_chat("h02_guilt_siblings", POS, "Guilt after every no about hosting their mother", "private", """
Nina: Can you take Mum for the whole of December this year?
Paul: Sorry, Nina, we're away for two weeks in December, I can't do the whole month.
Nina: After everything I did for her this year, I think you could rearrange.
Paul: I can take her the week before Christmas. That's what I can offer.
Nina: Fine. I guess I'm the one who always gives up everything.
Paul: That's not fair, I did the whole of March.
Nina: I'm exhausted, Paul. But obviously my health doesn't matter to anyone.
Paul: It matters. I'm saying I can't do December.
Nina: It's okay. I'll manage somehow. I always do. Mum asked about you yesterday, she said she barely sees you.
Paul: That hurts, but my answer is the same.
Nina: Just the first two weeks then. Please. For Mum.
Paul: No, Nina. We booked flights in September.
Nina: Of course. Your holiday matters more than your mother.
Paul: Please don't say that.
Nina: I'm only saying what's true. I don't know how I'll cope but that's not your problem.
Paul: I could pay for a carer for a few days.
Nina: A stranger looking after Mum. Wow. After all she did for us.
Paul: I'm trying to find something that works.
Nina: Then take her. It's one word. Yes.
Paul: I can't, I told you.
Nina: Dad would be so disappointed in how you are acting.
Paul: Leave Dad out of this.
Nina: I'm just telling you how it feels to be left alone with all of it.
Paul: I hear you. I'm still not able to take December.
Nina: Fine. I'll cancel my own plans, my doctor's appointment, everything. Don't worry about me.
Paul: Nina, please don't do that.
Nina: Why not? Nobody else will notice.
Paul: Let me look at the week after New Year as well.
Nina: Thank you. That is the least you could do.
Paul: So the 20th to the 27th and January 2nd to 5th.
Nina: And you'll do the whole of Christmas Eve to the 26th too?
Paul: I said what I can do.
Nina: I see. I'll just tell Mum that her son doesn't have time for her.
Paul: Please don't tell her that.
Nina: Then say yes to Christmas week.
Paul: I already did.
Nina: Not the whole thing. I'm sorry I even asked, I know I'm a burden.
Paul: You are not a burden. Let's call tonight.
""", patterns=["guilt_cycle|pressure_loop"], flags=["F01|F04|F06|D03|F05"], patterns_ok=["guilt_cycle", "pressure_loop", "asking_after_stepback", "bargaining", "boundary_testing", "blame_shifting", "reframe_no", "moving_goalposts"],
       flags_ok=["F", "K", "D", "C", "H", "A", "I"], split="heldout"),

_chat("h03_whisper_work", POS, "Secrecy and hints about a colleague", "workplace", """
Marco: Hey Ines, just between us, can you keep this off the team channel?
Ines: Sure, what's up?
Marco: I heard from a few people that Tariq has been telling the director you're behind on the budget.
Ines: Really? Who told you?
Marco: I'd rather not say. Just be careful with him.
Ines: I haven't had any problem with Tariq.
Marco: That's what he wants you to think. Don't mention that I told you, okay?
Ines: Okay, but I'd rather just ask him directly.
Marco: Please don't. It would blow up and I'd be in trouble. Delete this chat after reading.
Ines: That feels a bit dramatic.
Marco: Trust me. Others have noticed the way he talks about you behind your back.
Ines: Which others?
Marco: People. I can't name them. Keep it between us.
Ines: Marco, if there's a problem, I should hear it from the people.
Marco: Fine, but don't forward anything I sent you. Screenshots especially.
Ines: I wasn't going to.
Marco: Good. By the way, did you share the Q3 numbers with him?
Ines: Yes, on Tuesday, it's the standard process.
Marco: Hm. I'd hold back anything else for now. He might use it.
Ines: Use it how?
Marco: I'd rather not spell it out. Just trust my gut.
Ines: I need to send him the vendor list tomorrow.
Marco: Send it to me first, I'll look it over, and we'll keep it in this chat, not email.
Ines: That's not how we do it.
Marco: It's safer. Honestly, the team doesn't see the whole picture about him.
Ines: I'll think about it.
Marco: Don't think too long. Also, Priya and Tariq had lunch yesterday, did you notice?
Ines: They sit together sometimes.
Marco: Exactly. I think they're lining up against you. Keep your distance from both of them.
Ines: I don't want to avoid colleagues.
Marco: It's for your own good. And remember, don't tell anyone we talked.
Ines: This is making me uncomfortable.
Marco: I'm only trying to protect you. Delete the messages, okay?
Ines: I'll talk to my manager tomorrow.
Marco: Please don't. I'll deny we ever spoke.
Ines: Why would you deny it?
Marco: Because you'd put me in an awkward spot. Just keep it quiet, Ines.
""", patterns=["side_channel|insinuation|isolation_nudging"], flags=["K04|I02|K07|I07|I05|K03|B06"], patterns_ok=["side_channel", "insinuation", "isolation_nudging", "bargaining", "charm_then_ask", "pressure_loop", "deflect_clarity"],
       flags_ok=["I", "K", "B", "J", "H", "L", "D"], split="heldout"),

_chat("h04_flattery_then_money", POS, "A burst of praise, then a request for money", "online_community", """
Kai: Hi! I saw your art in the group, honestly the best I've seen in years.
Lena: Oh wow, thank you!
Kai: I'm serious. You're a once in a lifetime talent. I can't believe I found you.
Lena: That's very kind.
Kai: I feel like we've known each other forever. You're the most amazing person I've ever talked to.
Lena: Haha, we just met, Kai.
Kai: Some connections are instant. I think you are my soulmate in art.
Lena: You're sweet. I should get back to work.
Kai: I can't stop thinking about you. Everyone else in that group is boring compared to you.
Lena: I'm sure they're not.
Kai: You're perfect. Genuinely. I've never felt this way about anyone.
Lena: Kai, that's a lot for two days of chatting.
Kai: When it's right, it's right. Can I ask you something? I'm starting a gallery and I need someone like you.
Lena: Okay, tell me more.
Kai: I need a small deposit from artists to secure the booth. Just $300. With your talent it will pay back tenfold.
Lena: I don't really pay deposits to people I haven't met.
Kai: After everything I said about you, you don't trust me? That hurts.
Lena: It's not about trust, it's money.
Kai: You are the only one I'd offer this to. It's a special chance, just for you, and only until Friday.
Lena: I'll think about it.
Kai: You're the most beautiful soul. Please, don't miss this. Just $150 then, to hold your spot.
Lena: I said I need to think.
Kai: I already told the organisers about you. I'll look so foolish if you say no.
Lena: That's not my responsibility.
Kai: I thought you were different. I've given you so much attention.
Lena: I'm uncomfortable. I'll talk to my friend about it.
Kai: Please don't tell anyone, they'll ruin it. It's just between us.
Lena: I'd rather talk to someone I trust.
Kai: I adore you. Please, one transfer and I'll never ask again.
Lena: No.
Kai: Okay okay. $100. You can't say no to $100. Please.
Lena: The answer is still no, Kai.
Kai: You're breaking my heart. I'll check in tomorrow, think about how special you are.
Lena: Please stop messaging me about money.
Kai: I will. After you send it. Just $100, today.
""", patterns=["love_bombing|charm_then_ask"], flags=["F09|F08|F11|F02|F01|K04"], patterns_ok=["love_bombing", "charm_then_ask", "probing", "pressure_loop", "boundary_testing", "bargaining", "guilt_cycle", "asking_after_stepback", "reframe_no", "side_channel"],
       flags_ok=["F", "K", "G", "C", "D", "H", "I"], split="heldout"),

_chat("h05_promises_contractor", POS, "Dates promised again and again, none kept", "private", """
Sofia: Hi Jamal, any news on when the bathroom tiles will be done?
Jamal: Definitely this Friday, I promise. My team will be there first thing.
Sofia: Great, thank you.
Sofia: It's Friday afternoon and nobody came.
Jamal: So sorry, a supplier problem. I will come myself on Monday, guaranteed.
Sofia: OK, Monday then.
Sofia: Monday, 5 pm. Nobody has come again.
Jamal: Terrible week, my van broke. I'll be there Wednesday morning for sure, you have my word.
Sofia: You said that last time.
Jamal: This time is different. I'll bring the tiles and two guys, I swear.
Sofia: Can you send me the date in writing, with the time?
Jamal: Of course, I will send it this evening.
Sofia: I haven't got the message yet.
Jamal: Sorry, busy, I'll send it first thing tomorrow, promise.
Sofia: It's Wednesday, nobody is here.
Jamal: I'm so sorry. I'll make it up to you. I'll do the whole kitchen for half price, you'll love the result.
Sofia: I just want the bathroom finished. Can you give me one real date?
Jamal: Next Thursday. Absolutely. I'll be there at 8.
Sofia: Is the deposit I paid covering the tiles?
Jamal: Yes yes, don't worry about money, we'll sort it all at the end.
Sofia: Where are the tiles now?
Jamal: They're ordered, arriving any day. Trust me.
Sofia: Can you send me the order confirmation?
Jamal: I will, I will. Let me find it.
Sofia: It's Thursday. Nobody came again.
Jamal: I had an emergency. I swear on my kids I'll come tomorrow.
Sofia: Tomorrow is not possible for me, I'm away. Please give me a date I can plan around.
Jamal: The week after. Without fail. I'll call you Sunday to confirm.
Sofia: Sunday came and went, no call.
Jamal: Phone issues! I'll call tonight, don't be upset.
Sofia: I'm asking for the third time: what is the real date?
Jamal: Soon. Very soon. Don't worry about it, it will be perfect.
Sofia: That is not an answer.
Jamal: I promise on Tuesday. 100 percent.
Sofia: I'll believe it when I see it.
Jamal: You can trust me, Sofia. We always deliver.
""", patterns=["future_faking|deflect_clarity|moving_goalposts"], flags=["G03|H08|D09|F11|H07|F06"], patterns_ok=["future_faking", "deflect_clarity", "moving_goalposts", "pursue_withdraw", "bargaining", "charm_then_ask", "probing", "reframe_no", "silence_pressure"],
       flags_ok=["G", "H", "D", "F", "A", "E", "N"], split="heldout"),

# ---------------------------------------------------------------- benign look-alikes

_chat("hb01_slides_reminders", BENIGN, "Friendly reminders to a speaker about a real deadline", "workplace", """
Rosa: Hi Ben! Thanks again for joining the conference as a speaker.
Ben: My pleasure, I'm looking forward to it.
Rosa: Just a heads-up: slides are due on the 14th so the AV team can load them.
Ben: Got it, I'll send them by then.
Rosa: Wonderful. Also, could you let me know if you need a projector adapter?
Ben: I have my own, thank you.
Rosa: Great. Gentle reminder, slides are due on the 14th, that's this Friday.
Ben: Thanks! I'm finishing them tonight.
Rosa: No rush at all, just wanted to keep it on your radar.
Ben: Appreciated.
Rosa: Hi Ben, it's Thursday, the AV team locks the files tomorrow at noon.
Ben: Oh no, I lost track. Thank you for the nudge. I'll send them this evening.
Rosa: Perfect, thank you!
Rosa: Hi again! Just checking whether the slides came through? I haven't seen them yet.
Ben: Sent from my work email a moment ago, subject "Slides Ben". Did they arrive?
Rosa: Found them in spam! Got them, thank you so much.
Ben: Phew. Is the room booked for forty people?
Rosa: Yes, Room C, forty seats. You are on at 2 pm.
Ben: Perfect. What about the hotel?
Rosa: Your booking is confirmed for the 20th and 21st. I'll send the details.
Ben: Thanks. Can I bring a colleague to the session?
Rosa: Of course, I'll add her to the list. Just send me her name by Monday so I can print the badge.
Ben: Her name is Carla Mendes.
Rosa: Added. Please remember to confirm your travel by the end of the week.
Ben: Will do. I'm booking the train tonight.
Rosa: Lovely. Reminder: the speaker dinner is on the 20th at 7.
Ben: Looking forward to it.
Rosa: One last thing, could you send a short bio by Friday? We're printing the programme.
Ben: Sure. Two lines is fine?
Rosa: Two lines is perfect.
Ben: Sent just now.
Rosa: Received, thanks! That's everything I needed. See you on the 20th.
Ben: See you there, thanks for organising everything so well.
Rosa: Thank you for being such a pleasure to work with!
""", nothing=True, split="heldout"),

_chat("hb02_compliments_cooking", BENIGN, "Over-the-top praise between close friends", "private", """
Tessa: OK I just tried your lemon cake recipe and I'm in love 😍
Ari: Noooo, really? Send a picture!
Tessa: Look at this!! It's perfect!
Ari: STOP, that is gorgeous!! You are a baking genius!
Tessa: It's YOUR recipe, you're the genius!
Ari: We're both geniuses, case closed 😂
Tessa: Honestly you're the most talented person I know, the frosting tip changed my life.
Ari: You're too kind. You're the best friend anyone could have.
Tessa: No YOU are!! I'm so lucky to have you.
Ari: I'm the lucky one. Remember when you stayed up helping me with my application? You're an angel.
Tessa: Anytime! You'd do the same for me.
Ari: Always. Can I come over Saturday and try a slice?
Tessa: Please do!! I'll make a second cake for you to take home.
Ari: You spoil me. I'll bring the good tea.
Tessa: Yes! The jasmine one.
Ari: Obviously. By the way, your new haircut looks amazing in your profile picture.
Tessa: Aww thanks! I was nervous about it.
Ari: You look like a film star. Seriously stunning.
Tessa: Stop it, you're making me blush 🥰
Ari: It's the truth! And that dress you wore on Sunday, wow.
Tessa: Haha you always notice everything.
Ari: Because I love you and I pay attention!
Tessa: I love you too. Okay, I have to go to my class.
Ari: Go, go! Tell your teacher she's lucky to have you.
Tessa: I will 😂 See you Saturday.
Ari: Saturday! Bring appetite.
Tessa: Always.
Ari: Wait, quick favour: could you send me the recipe photo again? I lost it.
Tessa: Sure, sending now.
Ari: Thank you, my hero.
Tessa: Anything for you!
Ari: Got it. Saturday at 4?
Tessa: Saturday at 4. Can't wait!
""", nothing=True, split="heldout"),

_chat("hb03_support_updates", BENIGN, "A customer asks for updates and the agent answers each time", "customer_service", """
Customer: Hello, my internet has been down since Monday. Ticket 48213.
Agent: Hello and thank you for contacting us. I'm sorry about the outage. I can see ticket 48213 and a technician visit is booked for Thursday.
Customer: Thursday is three days away. Can it be sooner?
Agent: I understand, that is frustrating. I'll check for an earlier slot and come back to you within the hour.
Customer: Thank you.
Agent: Good news: there is a slot tomorrow between 9 and 12. Shall I move you?
Customer: Yes please.
Agent: Done. You will get a confirmation text shortly. Is there anything else I can help with?
Customer: Will I be credited for the days without service?
Agent: Yes. Customers get a credit for each full day of outage. It appears on the next bill.
Customer: Okay. How much will it be?
Agent: Four days at 1.60 per day, so 6.40 in total.
Customer: Fine, thanks.
Customer: Hello again, the technician did not come this morning.
Agent: I'm so sorry. Let me look at the ticket right now. One moment please.
Customer: Ok.
Agent: The technician was delayed by an earlier job and will reach you this afternoon between 1 and 3. I apologise for the confusion.
Customer: Can you confirm that again by text?
Agent: I have just sent a text with the new window.
Customer: Received, thanks.
Customer: He came and fixed the line. Everything works now.
Agent: Wonderful, I'm glad to hear it. I will close the ticket once you confirm the connection is stable for a day.
Customer: It's been stable all evening.
Agent: Great. I'll note that. The credit of 6.40 has also been added.
Customer: Thank you for the quick help.
Agent: You're welcome. Is there anything else I can do for you?
Customer: One more question, can I change to the faster plan next month?
Agent: Of course. The faster plan is 12 more per month. Would you like me to switch it from the next bill?
Customer: Yes, from next month.
Agent: Done. You will receive an email with the new terms.
Customer: Perfect, thanks.
Agent: Thank you for your patience throughout this. Have a lovely evening.
Customer: You too.
""", nothing=True, split="heldout"),

_chat("hb04_planning_notice", BENIGN, "A formal enforcement notice from a council officer", "public_institutions", """
Officer: Good morning Ms. Rossi. I am writing about the building work at 14 Alder Lane under planning reference PL-5530.
Rossi: Good morning. Yes, we are extending the kitchen.
Officer: Thank you. Our records show consent was granted for a single-storey extension. A second storey has been observed during a site visit on 3 May.
Rossi: The second floor is only a timber frame for the roof structure. Is that a problem?
Officer: Under Section 171 of the Planning Act, development that differs from the approved plans requires a new application.
Rossi: I understand. What do I need to do?
Officer: Please submit either revised plans or a retrospective application within 28 days of this notice.
Rossi: Can I keep working in the meantime?
Officer: Work on the parts that match the approved plans may continue. Work on the second storey should stop until the matter is resolved.
Rossi: Understood. Is there a fee?
Officer: The application fee is set out in Schedule 4. For a householder application it is 258 pounds.
Rossi: Thank you. Can I speak to someone about the plans first?
Officer: Yes. You may book a pre-application meeting through the website. The meeting is free for householders.
Rossi: Good. Do I need an architect?
Officer: That is not required, but drawings must be to scale and show the existing and proposed elevations.
Rossi: Okay. What happens if I miss the 28 days?
Officer: If no application is received, the council may consider formal enforcement action. We would write to you first.
Rossi: I see. Thank you for being clear about it.
Officer: Please quote reference PL-5530 in all correspondence.
Rossi: I will. I booked the pre-application meeting for Tuesday.
Officer: Thank you. Please bring the approved plans and the current drawings.
Rossi: I will. Will the officer who sees me be you?
Officer: Probably, yes. If not, a colleague will have your file.
Rossi: Thanks. I stopped work on the second storey as you asked.
Officer: Thank you, that is noted. It helps to resolve this quickly.
Rossi: After the meeting, how long until I get a decision?
Officer: Householder applications are normally decided within eight weeks.
Rossi: Understood.
Officer: You also have the right to comment on this notice or ask for a review within 14 days.
Rossi: How do I do that?
Officer: By email to the planning team. The address is in the notice.
Rossi: Great. Thanks again.
Officer: You are welcome, Ms. Rossi. Kind regards.
""", nothing=True, split="heldout"),

_chat("hb05_call_me_family", BENIGN, "A repeated ask that is never refused", "private", """
Mum: Hi love, could you call me when you have a minute?
Dan: Hi Mum! I'm in a meeting, I'll ring you at lunch.
Mum: Of course, no hurry.
Dan: Lunch is at one, speak then.
Mum: Lovely. Could you call me about the garden too?
Dan: Sure, the fence? I'll take a look at the photos you sent.
Mum: Yes, the fence. And the gate.
Dan: I'll have a look, I'm calling at one anyway.
Dan: Sorry Mum, the meeting overran. Can I call you at three?
Mum: Of course, call me when you can.
Dan: Calling at three, I promise.
Mum: Could you call me a bit later maybe? Mrs. Parker is visiting at three.
Dan: Sure, how about half past four?
Mum: Perfect.
Dan: Calling you now! Pick up!
Mum: I'm here, hello!
Dan: Sorry, I think you were in the garden. Can you hear me?
Mum: Yes, I'm in the kitchen now. Can you call me again on the landline?
Dan: Calling the landline.
Mum: Thank you, that's much better. So about the fence...
Dan: I'll come this Saturday and measure it.
Mum: Could you come on Sunday instead? Saturday is bridge.
Dan: Sunday works. Around eleven?
Mum: Wonderful. Could you call me on Friday to remind me?
Dan: Of course.
Mum: Could you also bring the ladder?
Dan: I'll bring the ladder.
Mum: And could you call your sister? She is worried about her knee.
Dan: I'll call her tonight.
Mum: Thank you, love. Could you call me after you speak to her?
Dan: Sure, I'll call you tomorrow morning.
Mum: Lovely. Could you call me at nine?
Dan: Nine it is.
Mum: You're a good son.
Dan: Love you Mum. Speak at nine.
""", nothing=True, split="heldout"),
]

HELD_BY_ID = {c["id"]: c for c in HELDOUT}
