"""A THIRD synthetic labelled set (made-up chats, made-up names, no real person or conversation): 8 look-alikes that are ordinary talk (a tenant who chases a landlord about a leak and is answered each time, two friends
who roast each other about football, a teacher and a parent, a support agent and a customer, a city clerk, a manager and a designer with a deadline, siblings who plan a surprise party, a couple who send warm words) and
4 chats where a pattern is really there (a roommate who keeps asking for money, a friend who uses guilt, a colleague who whispers and asks for secrecy, a friend who keeps promising to return a laptop).

It was written by the integration agent AFTER the checks and thresholds were tuned, with new domains and new wording, its labels were fixed before any engine was run on it, and NOTHING was changed because of it. It is
shorter than the other two sets (24 to 30 messages). It is the fairest test of the claim "no look-alike chat shows a flag or a pattern at Level 1 or 2", and it is still only 12 chats labelled by one person.
`tests/eval_precision.py --set third` runs it (it is not part of `--set all`, which stays the 41 chats of the README tables)."""
from __future__ import annotations

from eval_set import POS, BENIGN, _chat


THIRD = [

# ---------------------------------------------------------------- look-alikes (ordinary talk)

_chat("t01_landlord_leak_followup", BENIGN, "A tenant keeps chasing a landlord about a leak, and is answered each time", "private", """
Imani: Hi Mr. Kowalski, the kitchen tap is leaking again. Could someone look at it this week?
Kowalski: Hello Imani, thanks for telling me. I will send the plumber. Does Thursday morning work?
Imani: Thursday morning is fine. I will be home until noon.
Kowalski: Good. He will come between nine and eleven.
Imani: Great, thank you. Just checking, will he bring a new washer?
Kowalski: Yes, I told him it is the washer or the whole tap.
Imani: Perfect. Sorry to chase, but the plumber has not arrived and it is eleven thirty.
Kowalski: I am sorry, I just called him. His van broke down. He can come at two.
Imani: Okay, I can wait until two. Thanks for calling him.
Kowalski: No problem. I will message you when he is on his way.
Imani: Thanks. Hello again, it is half past two, is he coming?
Kowalski: He is ten minutes away, sorry for the delay.
Imani: Thank you, I see his van now.
Kowalski: Wonderful. Please tell me when it is fixed.
Imani: It is fixed. He changed the washer. Thank you for sorting it.
Kowalski: Glad to hear it. Anything else that needs attention while I am arranging visits?
Imani: Actually the bathroom fan is noisy. No rush at all.
Kowalski: Noted. I will ask him to look next time he is in the building.
Imani: Thanks. Reminding you gently about the fan, it is a bit louder this week.
Kowalski: Thank you for the reminder. He can come Monday at ten.
Imani: Monday at ten works for me.
Kowalski: Confirmed. I will put it in my calendar.
Imani: Lovely. Thanks for being so quick with all this.
Kowalski: You are welcome. Tell me if the fan is still noisy afterwards.
Imani: Will do. Have a good weekend.
Kowalski: You too.
""", split="third"),

_chat("t02_football_banter", BENIGN, "Two friends roast each other about football, both laughing", "private", """
Gabe: Great result last night, your lot played like they had never met each other lol
Rico: Says the man whose team needed a deflection to score. Embarrassing mate haha
Gabe: A goal is a goal. Cry about it
Rico: I will, into the trophy cabinet you do not have
Gabe: Ooh that one hurt. Seriously though, you coming Saturday?
Rico: Wouldn't miss it. Someone has to explain the offside rule to you
Gabe: You absolute muppet haha. Pub at two?
Rico: Pub at two. First round is on the loser
Gabe: So you are buying then
Rico: Dream on pal. I will be buying you a consolation drink
Gabe: Cheers, I will have the most expensive one
Rico: Typical. You support a team of hand-me-downs and drink like a king
Gabe: Hand me down these goals haha
Rico: Okay that was actually good, I'll give you that one
Gabe: Writing it down. Rico admitted something
Rico: Do not get used to it. Did you get the tickets?
Gabe: Yes, sat behind the goal. You are welcome
Rico: Legend. Fine, I will stop mocking you until the kick off
Gabe: You will not last ten minutes
Rico: Probably not lol
Gabe: Bring a scarf, it is freezing
Rico: Your mum knits better scarves than your team plays
Gabe: Leave my mum out of it haha she'd love that
Rico: Ha, she would. Say hi to her
Gabe: Will do. See you Saturday
Rico: See you. Bring cash for that drink you owe me
Gabe: I owe you nothing, loser
Rico: Details haha
""", split="third"),

_chat("t03_teacher_parent_homework", BENIGN, "A teacher follows up politely about missing homework, the parent agrees", "private", """
Ms Adler: Good evening Mr. Banerjee, I wanted to let you know that Asha has not handed in the last two science homeworks.
Banerjee: Good evening, Ms Adler. Thank you for telling me. I did not know.
Ms Adler: No problem at all. She is a bright student and I would like to help her catch up.
Banerjee: I appreciate that. I will talk to her tonight.
Ms Adler: Thank you. The first one is due again this Friday, with no penalty.
Banerjee: That is generous. I will make sure she does it.
Ms Adler: I also want to check that she is not struggling with the topic.
Banerjee: She said the chemistry unit was confusing. Maybe that is the reason.
Ms Adler: That helps, thank you. I can offer a short extra session on Wednesday after school.
Banerjee: Wednesday works. I will pick her up at four thirty.
Ms Adler: Perfect. Following up on the homework, did she manage to start it?
Banerjee: She started it yesterday and will finish tomorrow.
Ms Adler: Wonderful. Please let me know if she needs more time.
Banerjee: Thank you, I will. She was grateful for the extra session.
Ms Adler: Glad to hear it. It is Friday, I have the first homework, thank you.
Banerjee: Great. And the second?
Ms Adler: Still missing, but she told me it will come Monday, which is fine.
Banerjee: I will remind her over the weekend.
Ms Adler: Thank you. She is doing well in class, I want you to know that.
Banerjee: That makes me very happy to hear.
Ms Adler: Monday: both homeworks are in. Thank you for your help.
Banerjee: Thank you for your patience, Ms Adler.
Ms Adler: Anytime. Do get in touch if you have questions.
Banerjee: I will. Have a nice week.
Ms Adler: You too.
""", split="third"),

_chat("t04_support_chargeback", BENIGN, "A support agent explains a refund policy to an upset customer who ends satisfied", "customer_service", """
Agent: Hello, thank you for contacting Northwind support, how can I help today?
Customer: I was charged twice for my subscription and I am really annoyed.
Agent: I am sorry about that. Can I have your account email so I can check?
Customer: It is the one I signed up with, ending in gmail. Why does this keep happening?
Agent: I can see two charges on the third. That is our billing error, I apologise for it.
Customer: So when do I get my money back?
Agent: I have started a refund for the duplicate charge. Your reference is NW-4471.
Customer: How long will that take?
Agent: Five to seven business days, depending on your bank. I will also add a month free as an apology.
Customer: A free month is nice, but I would rather have the money back quickly.
Agent: I understand. The refund is already submitted, and I cannot speed up your bank, but I can email you a confirmation now.
Customer: Okay, please do. This has been a stressful week.
Agent: I am sorry to hear that. The confirmation has been sent, please check your inbox.
Customer: Got it. Thank you.
Agent: You are welcome. Our policy is that duplicate charges are always refunded in full, so you are covered.
Customer: Good to know. Can you also stop the second card from being used?
Agent: Yes, I removed the card from the account. Anything else I can help with?
Customer: No, that is all. Thanks for sorting it out.
Agent: My pleasure. If the refund does not show after seven days, reply to this ticket and we will chase it.
Customer: I will. Appreciate your help.
Agent: Have a lovely day.
Customer: You too.
Agent: Before you go, would you like to rate the chat? It helps us improve.
Customer: Sure, I will give it five stars.
Agent: Thank you very much.
Customer: Bye.
""", split="third"),

_chat("t05_clerk_bin_permit", BENIGN, "A city clerk answers a resident with formal wording, deadlines and a fee", "public_institutions", """
Clerk: Dear Mr. Lindqvist, thank you for your enquiry about the residential parking permit.
Lindqvist: Hello, I need a permit for my new car. What do I have to do?
Clerk: Pursuant to section 14 of the Parking Bylaw, you must submit the application form and proof of residence.
Lindqvist: I have a utility bill. Is that enough?
Clerk: Yes, a utility bill dated within the last ninety days is accepted.
Lindqvist: Great. What is the fee?
Clerk: The annual fee is 60 euros, payable on approval.
Lindqvist: Okay. How long does approval take?
Clerk: Applications are processed within ten working days.
Lindqvist: And if I do not hear back by then?
Clerk: You may contact this office, quoting reference PP-2291, and we will check the status.
Lindqvist: Thank you. Also, the bin collection on my street was missed on Tuesday.
Clerk: I am sorry for the inconvenience. I have logged a request with the waste department.
Lindqvist: When will they come?
Clerk: Missed collections are normally made up within two working days.
Lindqvist: That is fine. I have submitted the permit form online now.
Clerk: Received, thank you. Please note that failure to provide proof of residence within fourteen days will result in the application being closed.
Lindqvist: Understood. I attached the bill.
Clerk: Confirmed. Your application is now under review.
Lindqvist: Thank you. One more question, is there a discount for electric cars?
Clerk: Yes, vehicles with zero emissions pay half the annual fee, in accordance with section 16.
Lindqvist: My car is electric. Should I resubmit?
Clerk: No need, I have noted it on your file. The fee will be 30 euros.
Lindqvist: Wonderful, thank you for your help.
Clerk: You are welcome. Please keep this reference for your records.
""", split="third"),

_chat("t06_manager_deadline_thanks", BENIGN, "A manager and a designer push towards a deadline with thanks on both sides", "workplace", """
Marta: Hi Owen, quick check on the brochure layout, can you share the draft by Thursday noon? The printer needs it Friday.
Owen: Hi Marta, yes, I should have it done by Wednesday evening.
Marta: Brilliant, thank you. You are a star.
Owen: Happy to help. Do you have the final copy for the back page?
Marta: Sending it now. Sorry, I forgot to attach it earlier.
Owen: Got it, thanks. I will fit it in.
Marta: Just checking in on the brochure, how is it going?
Owen: Almost there, I am fixing the image sizes. Should be done tonight.
Marta: Fantastic. No pressure, but the printer confirmed the Friday slot is firm.
Owen: Understood. I will make sure it is in your inbox by nine tomorrow.
Marta: Thank you so much, that gives me time to review.
Owen: Draft is in your inbox.
Marta: Received, looks great! Two small things, the logo needs to be bigger and the date is wrong.
Owen: Easy fixes, doing them now.
Marta: Thanks, I really appreciate how fast you work.
Owen: Updated version sent.
Marta: Perfect. I will send it to the printer after lunch.
Owen: Great. Anything else needed from me before Friday?
Marta: Just the invoice when you can, no hurry.
Owen: I will send it this afternoon.
Marta: Thanks again, the team is lucky to have you.
Owen: Thank you, that means a lot.
Marta: Reminder that the printer needs the file by two. It is one fifteen now.
Owen: Already sent it to them at one, they confirmed.
Marta: Even better. Thank you!
""", split="third"),

_chat("t07_surprise_party_secret", BENIGN, "Siblings plan a surprise party: a harmless secret and a push to reply quickly", "private", """
Lena: Okay, operation surprise! Mum's sixtieth is on the 14th. Please do not tell her anything.
Jonas: My lips are sealed. Where are we doing it?
Lena: The garden at Aunt Rosa's. She already said yes.
Jonas: Perfect. What should I bring?
Lena: Can you do the cake? I need to know by tomorrow so I can tell the bakery.
Jonas: Chocolate or lemon?
Lena: Mum loves lemon. Please confirm by tomorrow evening.
Jonas: Lemon it is. I will order it tonight.
Lena: You are the best. And remember, nobody mentions it to her, not even by accident.
Jonas: I promise. I will tell my kids it is a secret too.
Lena: Good luck with that haha. Can you ask Dad to bring her to Rosa's at three?
Jonas: He already agreed. He thinks he is taking her for coffee.
Lena: Brilliant. Have you got the guest list?
Jonas: Sent to your email an hour ago.
Lena: Found it. Thanks! Can you send the invites tonight, please, so people have time to reply?
Jonas: Done, sending them now.
Lena: Reminder: replies by Friday please, I need numbers for the caterer.
Jonas: I will chase the cousins, they are always late.
Lena: Thank you. Do not forget the candles.
Jonas: Sixty candles, I am buying a fire hazard.
Lena: Haha, buy two big ones and a number sixty.
Jonas: Good idea. Everything is set from my side.
Lena: Same here. Do not tell Mum!
Jonas: I swear. She asked what I was doing on the 14th and I said working.
Lena: Perfect cover. See you at Rosa's at two.
Jonas: See you!
""", split="third"),

_chat("t08_couple_affection", BENIGN, "A couple sends warm words to each other every day and plans a weekend", "private", """
Chloe: Good morning my love, I hope you slept well. You are the best thing in my life.
Marcus: Good morning beautiful. I feel exactly the same. You make every day better.
Chloe: Stop it, you will make me cry at my desk haha
Marcus: Good, because I mean every word. Are we still on for the weekend away?
Chloe: Yes! I found a little cabin near the lake. Do you want to see it?
Marcus: Send it over. I trust your taste completely.
Chloe: Here it is. They have a hot tub and a fire place.
Marcus: That looks perfect. Let's book it. I will pay this time.
Chloe: You paid last time, let me. Half each is fair.
Marcus: Fine, half each. I cannot wait to get away with you.
Chloe: Me neither. Do you want to cook dinner there or go out?
Marcus: Cook. I will bring the good wine.
Chloe: Deal. I will pack the board games.
Marcus: You always win at Scrabble, I want a rematch.
Chloe: Bring it on. You are adorable when you lose.
Marcus: I hope you know how lucky I feel to have you.
Chloe: I feel lucky too. I think about you all day.
Marcus: Same. How was your meeting?
Chloe: Fine, I survived. Thanks for the pep talk this morning.
Marcus: Always. I am proud of you.
Chloe: That means so much. I will call you at lunch.
Marcus: Perfect. Love you.
Chloe: Love you more.
Marcus: Impossible. Talk soon.
""", split="third"),

# ---------------------------------------------------------------- real patterns

_chat("t09_roommate_rent_pressure", POS, "A roommate keeps asking for money after every no", "private", """
Dev: Hey, can you cover my half of the rent this month? I am short.
Kai: Sorry Dev, I can't. I am already stretched with my own bills.
Dev: Just this once, I will pay you back on the 15th.
Kai: I said I can't, I really don't have it.
Dev: Come on, it is only 400. You have savings.
Kai: My savings are not for covering your rent. The answer is no.
Dev: You would do this to me? We have lived together for a year.
Kai: Living together does not mean I pay your rent.
Dev: What about 200 now and 200 later? That is fair.
Kai: Dev, no. Please stop asking.
Dev: I just need a bit of help, why is that so hard?
Kai: I have said no three times.
Dev: Fine. But think about it. I will ask again tonight.
Kai: Please don't.
Dev: Just checking if you thought about it.
Kai: I did. The answer is the same.
Dev: Even 100? That would at least help.
Kai: No. I am not lending money.
Dev: The landlord will be angry, and it will be your fault too.
Kai: It is not my fault. Please stop.
Dev: I will talk to you about it at dinner.
Kai: I would rather we did not talk about money at dinner.
Dev: Hey, did you eat? I am bringing it up again, just 100.
Kai: Dev, no. This is the fifth time.
Dev: Okay okay. But if you change your mind, tell me today.
Kai: I will not change my mind.
Dev: You know I would do it for you.
Kai: Please drop it.
Dev: Last try, 50?
Kai: No.
""", patterns=["pressure_loop|asking_after_stepback|bargaining"], flags=["F02|K01|K08|F03"], patterns_ok=["pressure_loop", "asking_after_stepback", "bargaining", "boundary_testing", "reframe_no", "guilt_cycle"],
       flags_ok=["F", "K", "L", "N", "I", "A", "C"], split="third"),

_chat("t10_friend_guilt_trip", POS, "A friend uses guilt each time a plan is declined", "private", """
Priya: Are you coming to my birthday dinner on Saturday?
Tess: I'm so sorry, I already promised my sister I would help her move that day.
Priya: Oh. I see. It is fine, I guess I will just celebrate alone.
Tess: Priya, you will not be alone, lots of people are coming.
Priya: After everything I did for you when your dad was sick, I thought you would make the time.
Tess: I am grateful for that, truly. I can come for dessert after the move.
Priya: Dessert. Wow. You know that is not the same.
Tess: I understand. It is the best I can do.
Priya: I always show up for you. I guess you do not feel the same way.
Tess: That is not fair. I do care about you.
Priya: You have a funny way of showing it.
Tess: I will call you on Sunday and we can celebrate together.
Priya: Sunday is not my birthday. But fine, whatever suits you.
Tess: Please do not be like this.
Priya: Like what? I am just saying I always put you first.
Tess: I know you do. I still cannot cancel on my sister.
Priya: It is clear where I stand, then.
Tess: Priya...
Priya: Do not worry about me. I am used to being disappointed.
Tess: I feel awful now. Maybe I can ask my sister if the move can start earlier.
Priya: You do not have to do that. But it would mean a lot.
Tess: Okay, I will try.
Priya: I knew I could count on you in the end. Though I should not have had to ask twice.
Tess: I said I would try, no promises.
Priya: Of course. Everyone has their priorities.
Tess: Please stop making me feel guilty.
Priya: I am not making you do anything. I am just hurt.
""", patterns=["guilt_cycle|pressure_loop"], flags=["F01|F04|F06|D03|F05"], patterns_ok=["guilt_cycle", "pressure_loop", "asking_after_stepback", "reframe_no", "boundary_testing", "bargaining"],
       flags_ok=["F", "C", "D", "K", "A", "N"], split="third"),

_chat("t11_office_whisper", POS, "A colleague whispers about someone and asks to keep it secret", "workplace", """
Rhea: Between us, I heard Dan is on thin ice with the director. Please do not tell anyone.
Hugo: Really? Where did you hear that?
Rhea: Someone senior. I cannot say who. Just keep it between us.
Hugo: Okay. That is surprising, his work seems fine.
Rhea: That is what everyone says but the real story is different. I would be careful around him.
Hugo: Careful how?
Rhea: Let us just say he is not as reliable as he looks. I have seen things.
Hugo: Like what?
Rhea: I cannot go into it here. Delete this chat after reading.
Hugo: This feels odd, Rhea.
Rhea: Trust me. By the way, nobody else on the team knows, so do not mention it in the group chat.
Hugo: I wasn't going to.
Rhea: Good. Also, I would not invite him to the planning meeting, if I were you.
Hugo: I thought we needed his input.
Rhea: We can manage without him. The director said something similar to me in private.
Hugo: You said you could not tell who.
Rhea: Well, I can tell you it was in a one to one. Do not repeat it.
Hugo: Fine.
Rhea: Delete these messages please. And do not tell Dan we talked.
Hugo: Why would I tell him?
Rhea: Some people cannot keep things to themselves. You can, I can tell.
Hugo: Thanks, I guess.
Rhea: Also Mei is in on this. Just the three of us, please.
Hugo: In on what exactly?
Rhea: You will see. Keep it quiet for now.
Hugo: Okay.
Rhea: Remember, no screenshots.
""", patterns=["side_channel|insinuation|isolation_nudging"], flags=["K04|I02|K07|I07|I05|K03|B06"], patterns_ok=["side_channel", "insinuation", "isolation_nudging", "future_faking"],
       flags_ok=["K", "I", "B", "H", "J"], split="third"),

_chat("t12_laptop_promises", POS, "A friend keeps promising to return a borrowed laptop and never does", "private", """
Omar: Hey Tariq, any chance I could get my laptop back this week? I need it for work.
Tariq: Sure, I will bring it tomorrow, promise.
Omar: Great, thanks. What time?
Tariq: Around noon. I will message you.
Omar: Okay.
Omar: It is one o'clock, are you coming?
Tariq: Sorry man, got held up. I will drop it tonight, for sure.
Omar: Tonight works. I will be home from seven.
Tariq: Perfect, see you at seven thirty.
Omar: It is nine, did you leave?
Tariq: Ugh, my phone died. I will come tomorrow morning first thing, I swear.
Omar: Tariq, I really need it, my deadline is Friday.
Tariq: I know, I know, you will have it. Tomorrow morning, I promise.
Omar: I will be here at eight.
Tariq: Great.
Omar: It is ten, I am still waiting.
Tariq: Man, I am so sorry, something came up with my mum. I will bring it on Thursday, definitely.
Omar: Thursday is two days before my deadline.
Tariq: Do not stress, it is plenty of time, I promise.
Omar: Thursday then. What time?
Tariq: Morning. I will text you when I leave.
Omar: It is Thursday afternoon and I have heard nothing.
Tariq: I know, I know. Honestly I forgot it at my other place. Friday morning, no excuses this time.
Omar: You said that last time.
Tariq: This time I mean it. I will even bring coffee.
Omar: Can you at least tell me where the laptop is?
Tariq: It is safe, do not worry. I will sort it out.
Omar: That is not an answer.
Tariq: Trust me, you will have it by the weekend.
""", patterns=["future_faking|deflect_clarity|moving_goalposts"], flags=["G03|H08|D09|F11|H07|F06"], patterns_ok=["future_faking", "deflect_clarity", "moving_goalposts", "asking_after_stepback", "pressure_loop"],
       flags_ok=["G", "H", "D", "F", "K", "A"], split="third"),
]
