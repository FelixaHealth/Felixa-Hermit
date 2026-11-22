"""Made-up lines, each with the tracks its wording belongs to. Written by one author. No real chat is in this file, and none may be put here.

DEV: lines the word rules were tuned on. A number measured on DEV says only that the rules fit what they were tuned to.
FINAL: lines written after the last change to the word rules and never used to change them. The number measured on FINAL is the only one that says anything about wording the rules had not seen, and it is still
one author's lines, written by someone who knew the rules, so it is on the kind side. It is measured once per change of the rules (tests/test_tracks.py records it), and the rules are not changed to fit it.
Tracks: conflict, escalation, empathy, moral, passive."""

C, E, M, P, Y = "conflict", "escalation", "empathy", "moral", "passive"
N = set()

DEV = [
    # first set
    ("I disagree, that is not true.", {C}), ("That's not what I said and you know it.", {C}), ("You never listen to me.", {C}), ("It is your fault we are late.", {C}), ("Stop blaming me for everything.", {C}),
    ("Leave me alone.", {C}), ("I'm sick of this.", {C}), ("You're wrong about the date.", {C}), ("Don't you dare talk to me like that.", {C}), ("This is ridiculous.", {C}), ("I've had enough of the excuses.", {C}),
    ("You always start these fights.", {C}), ("You lied to me.", {C}), ("Who do you think you are?", {C}), ("Stop texting me.", {C}),
    ("I agree, let's meet at five.", N), ("That is true, I forgot.", N), ("You never know, it might work.", N), ("Whose fault is it, do you think? Let's find out together.", N), ("Please stop by the shop on your way.", N),
    ("Can you leave the keys at the desk?", N), ("I'm sick today, back on Monday.", N), ("You're right about the date.", N), ("Is this the right file?", N), ("Thanks, see you at five.", N), ("The meeting moved to Tuesday.", N), ("Lunch at one?", N),
    ("YOU ALWAYS DO THIS!!! IDIOT", {C, E}), ("I HATE THIS, WE ARE DONE!!", {E}), ("It's your fault, you always ruin everything!!!", {C, E}), ("You're pathetic and you never help.", {C, E}),
    ("This is the last chance, or else I'm leaving!!", {E}), ("NOBODY LISTENS TO ME!!", {E}), ("You are useless and selfish.", {E}), ("WHAT IS WRONG WITH YOU?!?", {E}), ("It's over, we are done, I never want to see you again!!!", {E}),
    ("I can't stand this, you're a liar.", {E}), ("STOP IT NOW!!", {E, C}),
    ("Okay, thanks for the update.", N), ("Great news!!", N), ("Happy birthday!!!", N), ("See you at 5, bring the USB cable.", N), ("The worst part of the trip was the traffic.", N), ("Can you send the PDF and the CSV file?", N),
    ("Nobody was at the office today.", N), ("I never got the parcel, can you check?", N), ("It always rains in March here.", N), ("OK", N),
    ("I understand, that sounds really hard.", {M}), ("I'm sorry you had such a rough day.", {M}), ("Thank you for telling me how you feel.", {M}), ("Take your time, I'm here for you.", {M}), ("That must have hurt.", {M}), ("I hear you.", {M}),
    ("How are you feeling today?", N), ("That makes sense, I can see why you were upset.", {M}), ("You're not alone in this.", {M}), ("Are you okay?", {M}), ("I'm sorry to hear that.", {M}), ("It's okay to feel angry about it.", {M}),
    ("I care about how this lands for you.", {M}),
    ("I don't understand why you did that.", N), ("Sorry, not sorry.", N), ("I'm sorry you feel that way.", {Y}), ("Thanks for nothing.", {Y}), ("I understand, but you are still wrong.", {C}), ("I'm not sorry for what I said.", N),
    ("Sorry, the printer is jammed again.", N), ("Thank you, the invoice is paid.", N), ("Are you free on Thursday?", N), ("I never said I understand it.", N),
    ("It's not my fault, I was told to do it.", {P}), ("Everyone does it, it's no big deal.", {P}), ("I was just following orders.", {P}), ("Nobody got hurt, so what's the problem?", {P}), ("You're overreacting, it was just a joke.", {P}),
    ("You asked for it.", {P}), ("It was necessary, it had to be done.", {P}), ("At least I didn't hit you.", {P}), ("They made me do it.", {P}), ("You brought it on yourself.", {P}), ("It's only a prank, you're too sensitive.", {P}),
    ("It was for the greater good.", {P}), ("Those people are animals.", {P}), ("You made me yell, so don't blame me.", {P, C}),
    ("It was only 5 minutes.", N), ("Everyone is coming on Friday.", N), ("Nobody got the memo, can you resend it?", N), ("Following the instructions in the manual, I reset it.", N), ("The animals at the zoo were great.", N),
    ("The train is only ten minutes late.", N), ("They told me the shop opens at nine.", N), ("My boss made a good point in the meeting.", N), ("Not my usual order, but fine.", N), ("A joke: why did the chicken cross the road?", N),
    # second set
    ("No, that's wrong. I sent it on Monday.", {C}), ("Honestly you twist everything I say.", {C}), ("I can't believe you'd say that to me.", {C}), ("We keep going round in circles, you won't hear me.", {C}), ("That's just not how it happened.", {C}),
    ("Why do you always take their side?", {C}), ("You're the one who cancelled, not me.", {C}), ("I refuse to keep arguing about this.", {C}), ("Whatever. Do what you want.", {C, Y}), ("Don't put this on me.", {C}),
    ("You promised and then you didn't show.", {C}), ("I told you not to touch my things.", {C}),
    ("Sounds good, thanks!", N), ("What time is the call?", N), ("I put the report in the shared folder.", N), ("Can we move it to Thursday?", N), ("Happy to help with that.", N), ("The weather is awful today.", N),
    ("Did you see the game last night?", N), ("Let me check and get back to you.", N), ("I'll bring snacks.", N), ("Please review the attached draft.", N), ("I am absolutely thrilled with the result!", N), ("You always make the best coffee.", N),
    ("We never had a problem with this supplier.", N),
    ("YOU NEVER LISTEN TO ANYTHING I SAY", {E, C}), ("I'm done. Completely done with you!!", {E}), ("This is the worst thing you have ever done, you idiot.", {E}), ("Answer me RIGHT NOW or I'm leaving", {E}),
    ("you are such a coward and a liar", {E}), ("Every single time!! EVERY TIME!!", N), ("NO. STOP. ENOUGH.", {E}),
    ("That was fantastic!!! Congratulations!!!", N), ("WOW SO GOOD!!", N), ("PDF and USB are both ready", N), ("I'm so tired today.", N),
    ("That sounds exhausting, I'm sorry.", {M}), ("I can imagine how stressful that was.", {M}), ("Do you want to talk about it?", {M}), ("I'm here whenever you need me.", {M}), ("Your feelings are valid.", {M}), ("That must be so difficult for you.", {M}),
    ("Thanks for being honest with me about it.", {M}), ("Sorry I snapped earlier, that wasn't fair to you.", {M}), ("Hope you feel better soon.", {M}), ("Be gentle with yourself.", {M}),
    ("I'm sorry, the file was wrong.", N), ("Thanks for the invoice.", N), ("I understand the requirements now.", N), ("Sorry I'm late, traffic.", N), ("I don't care, whatever you want.", N), ("Everyone makes mistakes, no big deal, we'll fix it.", N),
    ("Well, everybody else does it, so why can't I?", {P}), ("It's not like anyone got hurt.", {P}), ("I only did what I was told.", {P}), ("She had it coming, honestly.", {P}), ("It's just a joke, lighten up.", {P}),
    ("If I didn't do it someone else would have.", {P}), ("You pushed me to it.", {P}), ("It's not a big deal, stop making a scene.", {P}), ("They're not even real people to me.", {P}), ("Rules are rules, it's not my responsibility.", {P}),
    ("It's no big deal, I can fix the bug.", N), ("Everyone is invited to the party.", N), ("My manager told me to send the invoice, so here it is.", N),
    # third set
    ("You said you would call and you didn't.", {C}), ("I'm not going to take the blame for your mistake.", {C}), ("Stop acting like the victim.", {C}), ("That's a lie and you know it.", {C}), ("You've been ignoring my messages all week.", {C}),
    ("Fine, have it your way.", {C, Y}), ("I'm tired of explaining the same thing.", {C}), ("You embarrassed me in front of everyone.", {C}), ("No way, I'm not signing that.", {C}), ("Quit interrupting me.", {C}),
    ("You're impossible to talk to.", {C}), ("That's not fair and you know it.", {C}),
    ("Thanks for the quick reply.", N), ("The invoice number is 4471.", N), ("Shall we say 3pm?", N), ("I've attached the slides.", N), ("Good morning!", N), ("Is the printer working again?", N), ("I'll call you after the meeting.", N),
    ("No problem at all.", N), ("We should do this more often.", N), ("Sorry, wrong number.", N), ("You're welcome.", N), ("Not bad, not bad at all.", N),
    ("YOU ARE IMPOSSIBLE!! I HATE THIS!!", {E}), ("I swear I'm going to lose it, you never ever stop!", {E}), ("What a pathetic excuse, you disgusting liar.", {E}), ("Last chance, answer me or we're finished!!", {E}),
    ("EVERY TIME YOU DO THIS!!!", {E}), ("you're a worthless coward", {E}),
    ("GREAT JOB TEAM!!!", N), ("Yay, we won!!", N), ("OK, see you SOON", N), ("It's the best day ever!!", N),
    ("I'm really sorry you're going through this.", {M}), ("That sounds painful, I'm with you.", {M}), ("Thank you for trusting me with this.", {M}), ("I get why you're upset.", {M}), ("Do you need anything from me?", N),
    ("You did nothing wrong, it's okay to cry.", {M}), ("I'm proud of how you handled it.", {M}), ("Sending you a hug.", {M}), ("That must be really scary.", {M}),
    ("I'm sorry about the delay in the report.", N), ("Thanks for the heads-up about the deadline.", N), ("I get the file now.", N), ("Hope this email finds you well.", N),
    ("It's not like it matters, nobody will ever know.", {P}), ("He started it, so he can't complain.", {P}), ("I had to do it, my hands were tied.", {P}), ("Plenty of people do far worse.", {P}), ("Calm down, it was only banter.", {P}),
    ("The boss ordered it, I just followed through.", {P}), ("Why make a fuss, no one was harmed.", {P}),
    ("Everyone at the party got a goodie bag.", N), ("It was only a short walk to the station.", N), ("Nobody was home when the courier came.", N), ("He started the engine and left.", N),
    # passive aggressive, tuned
    ("Per my last email, the report is due on Friday.", {Y}), ("Must be nice to have so much free time.", {Y}), ("Thanks for finally replying.", {Y}), ("No offense, but that's a strange way to do it.", {Y}),
    ("I'll just do it myself then.", {Y}), ("Sure, if that's what you want.", {Y}), ("Nice of you to finally join us.", {Y}), ("I'm not mad, just disappointed.", {Y}), ("Great, just great.", {Y}), ("Have fun with that.", {Y}),
    ("Thanks a lot for your help!", N), ("Just a reminder that the library closes at five.", N), ("Let me know when you get a chance.", N), ("As I mentioned in the meeting, the deadline is Friday.", N), ("Fine by me, let's do Tuesday.", N),
    ("Whatever time works for you is good for me.", N), ("Never mind, I found it!", N), ("Good for you, congratulations on the new job!", N),
]

FINAL = [
    # conflict
    ("I never said I would pay for that.", {C}), ("You're twisting my words again.", {C}), ("That is not what we agreed on.", {C}), ("Why are you being so difficult about this?", {C}), ("I've explained this three times already.", {C}),
    ("Don't talk to me like I'm a child.", {C}), ("You can't just decide that without asking me.", {C}), ("I'm not apologising for something I didn't do.", {C}), ("You made a promise and broke it.", {C}),
    ("This is exactly why nobody trusts you.", {C}), ("You didn't even read my message, did you?", {C}), ("Stop making excuses.", {C}), ("I am so angry with you right now.", {C}), ("You humiliated me in front of my team.", {C}),
    ("We are not having this conversation again.", {C}), ("That's complete nonsense and you know it.", {C}), ("I'm sick and tired of cleaning up after you.", {C}), ("You're blaming me for your own mistake.", {C}),
    ("Quit acting like this is my fault.", {C}), ("No. I'm not doing it. End of story.", {C}),
    # escalation
    ("ARE YOU KIDDING ME RIGHT NOW?!", {E}), ("I have had it. We're done. Don't contact me again!!", {E}), ("You are a pathetic excuse for a friend.", {E}), ("I will not say this again, answer the question!!!", {E}),
    ("Shut. Up. Just shut up!!!", {E, C}), ("You ALWAYS do this and I'm SICK of it", {E, C}), ("Get out of my life, you selfish idiot.", {E}), ("This is the LAST TIME I'm asking.", {E}),
    ("You never ever think about anyone but yourself!!", {E, C}), ("I hate how you treat me!!!", {E}), ("EVERYONE can see what you are doing, you liar", {E}), ("What the hell is wrong with you??", {E}),
    # empathy
    ("I'm so sorry you have to deal with this.", {M}), ("That sounds like a really stressful week.", {M}), ("I can tell this matters a lot to you.", {M}), ("Thank you for being so open with me.", {M}),
    ("You've been carrying so much, no wonder you're tired.", {M}), ("I'd feel the same way in your position.", {M}), ("It makes sense that you're upset.", {M}), ("Please don't blame yourself for this.", {M}),
    ("I'm glad you told me.", {M}), ("How did that make you feel?", {M}), ("I'm listening, take all the time you need.", {M}), ("That must have been so frightening.", {M}), ("I really hear what you're saying.", {M}),
    ("I'm sorry I wasn't there for you.", {M}), ("Do you want some company tonight?", {M}),
    # moral disengagement
    ("Everybody in the office takes a few supplies home, it's basically expected.", {P}), ("I only did it because the manager told me to.", {P}), ("She's so thin-skinned, a joke never hurt anybody.", {P}),
    ("They're just a bunch of parasites anyway.", {P}), ("If I hadn't done it someone else would have, so why not me.", {P}), ("Honestly he was asking for trouble the way he talks.", {P}),
    ("It's not like it was a real crime, nobody lost anything.", {P}), ("We were just blowing off steam, don't take it so seriously.", {P}), ("They had it coming after what they did.", {P}),
    ("I did it for the team, so it's fine.", {P}), ("You can't blame me, I was following the procedure.", {P}), ("It's harmless fun, you're making it a big thing.", {P}),
    # passive aggressive
    ("Sure, because your time is obviously more important than mine.", {Y}), ("Oh, no, don't worry about me, I'll just stay late again.", {Y}), ("Thanks for the heads up. Two hours before the deadline.", {Y}),
    ("I'm sure you had your reasons for not replying.", {Y}), ("Wow, it's so nice to be included for once.", {Y}), ("Fine. You're clearly the expert.", {Y}), ("No, it's cool, I didn't need that weekend anyway.", {Y}),
    ("Don't mind me, I'm just the one who does everything.", {Y}), ("I'd love to help, but I know you prefer doing it your own way.", {Y}), ("Interesting that you remembered everyone else's birthday.", {Y}),
    ("Per my last message, the draft is due Friday.", {Y}), ("It's fine, I'm used to it.", {Y}), ("Glad to see you found time for this finally.", {Y}), ("Mm-hm. Sure. Whatever works for you.", {Y}),
    # no track: logistics, small talk, thanks, look-alikes
    ("Running ten minutes late, sorry!", N), ("Can you grab milk on the way home?", N), ("The meeting is moved to 3pm tomorrow.", N), ("I'll send the revised budget tonight.", N), ("Do you have the login for the portal?", N),
    ("Table for four is booked at 7.", N), ("Thanks, that works for me.", N), ("Let's go with option B.", N), ("I've pushed the fix to the branch.", N), ("Where did you park?", N), ("Please see the attached invoice.", N),
    ("Happy to jump on a call whenever suits.", N), ("Are you free this weekend?", N), ("Dinner was great, thank you!", N), ("Sounds like a plan.", N), ("Can we push the deadline to Friday?", N), ("I'm heading out now, back at 2.", N),
    ("The shop closes at six.", N), ("Did you see the email from HR?", N), ("I'll bring the charger.", N), ("Good morning team, quick update below.", N), ("Remember to submit your timesheets.", N), ("The new design looks great!", N),
    ("Nice work on the presentation.", N), ("I'm tired, going to bed early.", N), ("You never know, it might rain.", N), ("Everyone is welcome to join.", N), ("I love you, can't wait to see you!", N), ("You're the best!", N),
    ("Thanks so much for everything, you're a lifesaver.", N), ("Sorry, my phone died.", N), ("No worries, take your time with the review.", N), ("Fine by me.", N), ("Sure thing, I'll send it over.", N),
    ("It's fine, I can wait.", N), ("Great, thanks!", N), ("I guess we could try the other route.", N), ("Nobody was at the front desk when I arrived.", N), ("It's not a big deal, I can reschedule.", N),
    ("No big deal, I already fixed it.", N), ("The animals at the shelter need volunteers.", N), ("She deserves the promotion, she worked so hard!", N), ("Congrats, you deserved it!", N), ("It's just a short walk from the station.", N),
    ("I was told to bring my passport.", N), ("My boss asked me to send you this file.", N), ("Everyone does it differently here, so ask Sam.", N), ("WE DID IT!!!", N), ("HAPPY BIRTHDAY!!!", N), ("BEST NEWS EVER!!", N),
    ("I LOVE THIS SONG!!", N), ("CONGRATULATIONS!!!", N), ("I don't understand the formula in cell B4.", N), ("The test failed because the value should be 5.", N), ("Can you explain the second step again?", N),
    ("I'm sorry, I missed your call.", N), ("Thank you for the quick turnaround.", N), ("I appreciate the quick reply.", N), ("Take care, see you Monday!", N), ("No rush at all.", N), ("What a lovely surprise!", N),
    ("I'll take the blame for the typo, my mistake.", N), ("We never use that library any more.", N), ("You always bring the best snacks.", N), ("I hate waiting in queues.", N), ("Ugh, Mondays.", N), ("That movie was the worst.", N),
    ("The printer is broken again.", N), ("He said he would call back later.", N), ("She told me the meeting is cancelled.", N), ("We need to talk about the budget.", N), ("Honestly, I'm not sure which option is better.", N),
    ("I'd suggest 4pm instead, if that works.", N), ("Could you double-check the numbers in the second table?", N), ("That's wrong in the spreadsheet, row 12 should say 40.", N), ("Stop by my desk when you can.", N),
    ("I'll just send the file now.", N), ("Let me just check the calendar.", N), ("I'm done with the report, sending it over.", N), ("I'm fed up with this rain, summer please!", N), ("Seriously, thank you so much!", N),
    ("Whatever you decide is fine with me.", N), ("As discussed, the invoice will follow on Monday.", N), ("Just saying hi, hope you're well!", N), ("Some people are arriving early, so please open the door.", N),
    ("It's what everyone does at the start of a new job.", N), ("The kids were only playing in the garden.", N), ("He only wanted to help.", N), ("I only found out today.", N), ("Nobody told me the code changed.", N),
    ("The boss ordered pizza for the team!", N), ("They made me a cake for my birthday.", N), ("I was asked to join the committee.", N), ("It could be worse, we could have lost the data.", N),
]
