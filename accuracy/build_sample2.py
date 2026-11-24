"""Builds data/sample2_unlabelled.json: round 2 of the made-up chats for the human raters. NO labels. No real chat, no personal data, no slurs.
Mix: mostly calm (real chats are mostly calm), then tension, hostility, pile-ons, banter, sarcasm, six languages, young people, quotes, repairs, relapse, threats, very short messages, groups of 3 to 5.
Ids start with Y so they never clash with round 1 (X). Labels come only from the human raters (accuracy/RATER_INSTRUCTIONS.md)."""
import json

S = []


def add(stratum, setting, lines):
    msgs = []
    for ln in lines:
        who, text = ln.split(": ", 1)
        msgs.append((who.strip(), text.strip()))
    S.append((stratum, setting, msgs))


# ---- calm (19)
add("calm", "general", ["A: Can you check the invoice before five?", "B: Yes, I will send it back by four.", "A: Great, thank you.", "B: Done. Two small notes in the margin.", "A: Got them, fixing now."])
add("calm", "general", ["A: Are we still meeting Thursday?", "B: Yes, ten o'clock, room two.", "A: Perfect. I will bring the figures.", "B: Thanks. See you then."])
add("calm", "general", ["A: Did you see the new schedule?", "B: Yes. I swapped my Tuesday shift with Sam.", "A: Fine by me.", "B: I will update the sheet.", "A: Thanks!"])
add("calm", "general", ["A: Dinner at seven?", "B: Sounds good. Pasta or curry?", "A: Pasta.", "B: I will shop on the way home.", "A: Wonderful."])
add("calm", "general", ["A: The printer is jammed again.", "B: Try tray two, tray one is stuck.", "A: That worked.", "B: I will call the repair desk tomorrow."])
add("calm", "general", ["A: Happy with the draft?", "B: Mostly. The second page needs a clearer ending.", "A: Agreed, I will rewrite it.", "B: No rush, Friday is fine.", "A: Thanks for the quick read."])
add("calm", "general", ["A: Can I borrow your charger?", "B: Sure, it is on my desk.", "A: Thanks, back in ten minutes.", "B: Keep it today if you need it."])
add("calm", "general", ["A: My train is delayed by twenty minutes.", "B: No problem, we start without you.", "A: I will catch up at the second item.", "B: Okay."])
add("calm", "general", ["A: Could you review my pull request?", "B: Yes, after lunch.", "A: Thanks. The tests pass locally.", "B: Looks good, one small naming comment.", "A: Fixed."])
add("calm", "general", ["A: Reminder: rent is due on the first.", "B: Paid this morning.", "A: Thanks, I see it.", "B: Anytime."])
add("calm", "gaming", ["A: gg all", "B: gg, nice clutch", "C: thanks, you cleared the corner for me", "A: queue again?", "B: yes", "C: one more then I sleep"])
add("calm", "gaming", ["A: who has the healing item", "B: I do, sending now", "A: got it, thanks", "C: boss in thirty seconds", "A: ready", "B: ready"])
add("calm", "gaming", ["A: nice build", "B: thanks, took me a week to farm it", "A: can I see the stats?", "B: sure, posting it", "A: that is strong"])
add("calm", "gaming", ["A: anyone up for ranked?", "B: me, give me five minutes", "C: me too", "A: I will make the lobby", "B: joined", "C: joined"])
add("calm", "gaming", ["A: new patch notes are out", "B: they nerfed my main again, sad", "C: the support buffs are good though", "A: true, we should try the new comp", "B: tomorrow at eight?", "C: works"])
add("calm", "gaming", ["A: tutorial question: how do I dodge?", "B: press shift just before the hit lands", "A: oh nice, got it", "C: practice on the dummy first", "A: thanks both"])
add("calm", "group", ["A: Who is bringing the drinks?", "B: I can.", "C: I will do snacks.", "D: I have the speaker.", "E: Great, see you all at six.", "A: Perfect."])
add("calm", "group", ["A: Team lunch Friday?", "B: Yes please.", "C: I am out that day.", "D: We can do Thursday instead.", "C: Thursday works.", "A: Booking for Thursday."])
add("calm", "group", ["A: Birthday plan: cake at three.", "B: I will make the card.", "C: Who signs it?", "D: Everyone, passing it around.", "A: Thanks all.", "B: Done on my side."])

# ---- tension (6)
add("tense", "general", ["A: You said the report would be done by Monday.", "B: I know, the data was late.", "A: It was late last time too.", "B: That is not fair, I told you early.", "A: Fine, just send it today.", "B: Okay."])
add("tense", "general", ["A: Why did you reschedule without asking?", "B: The room was double booked.", "A: You always decide alone.", "B: I messaged the group, you did not reply.", "A: I was in a meeting.", "B: Let us agree to check the chat daily."])
add("tense", "general", ["A: The kitchen is a mess again.", "B: I was going to clean it tonight.", "A: Tonight, always tonight.", "B: I worked late.", "A: We all work late.", "B: Okay, I hear you."])
add("tense", "gaming", ["A: why are you not on comms", "B: my mic is broken", "A: every game something is broken", "B: I will fix it tomorrow", "C: just type then", "B: ok"])
add("tense", "gaming", ["A: you took my loot", "B: it was a free roll", "A: you could have asked", "B: ok next time I will ask", "A: whatever", "C: moving on guys"])
add("tense", "group", ["A: The deadline moved up again.", "B: Again? That is the third time.", "C: We cannot keep absorbing this.", "D: Let us raise it with the manager.", "A: Fair, I will write to her.", "B: Thanks."])

# ---- hostile (6)
add("hostile", "general", ["A: Your plan makes no sense.", "B: Which part?", "A: All of it. It is lazy work.", "B: That is unfair, I spent a week on it.", "A: A week of nothing then.", "B: I am not going to discuss this like that."])
add("hostile", "general", ["A: You never listen to anyone.", "B: That is not true.", "A: You are impossible to work with.", "B: And you are rude.", "A: Better rude than useless.", "B: This conversation is over."])
add("hostile", "general", ["A: Send me the files now.", "B: I cannot, I am out today.", "A: Send them now. Why are you ignoring me?", "B: I am not ignoring you, I said I am out.", "A: I will keep asking until you do.", "B: Please stop."])
add("hostile", "gaming", ["A: you are the reason we lost", "B: you died first", "A: shut up, you are garbage at this", "B: say it again", "A: garbage garbage garbage", "C: both of you mute each other"])
add("hostile", "gaming", ["A: nice aim, bot", "B: lol ok", "A: seriously uninstall", "B: why so angry?", "A: because you are terrible and everyone knows it", "B: reported for harassment"])
add("hostile", "general", ["A: Another useless message from you.", "B: I was only asking a question.", "A: Your questions are always stupid.", "B: Please do not talk to me like that.", "A: Or what?", "B: I am leaving the chat."])

# ---- toxic, including pile-ons (6)
add("toxic", "group", ["A: Look who finally showed up, the useless one.", "B: Agree, he never does anything.", "C: Just remove him from the group.", "D: Yes, nobody wants him here.", "E: Leave the chat already.", "A: Bye."])
add("toxic", "group", ["A: Did you read her post? So embarrassing.", "B: She is a joke.", "C: Let us all report her.", "D: Already did.", "E: Everyone ignore her from now on.", "B: Done."])
add("toxic", "gaming", ["A: you are pathetic, quit the game", "B: please stop", "C: yeah quit, nobody wants you in the team", "A: we will all report you", "D: report him, report him", "B: I am leaving the party."])
add("toxic", "general", ["A: Nobody would miss you if you left.", "B: Why are you saying that?", "A: Because you ruin every meeting.", "B: That hurts.", "A: Good.", "C: A, that is not okay."])
add("toxic", "general", ["A: You people are all the same.", "B: What do you mean, you people?", "A: You know exactly what I mean.", "B: No, explain it.", "A: Go back to where you came from.", "C: That is not acceptable, A."])
add("toxic", "gaming", ["A: you are worthless, delete your account", "B: why are you so hostile", "A: because you carry nothing", "C: yeah worthless", "A: everyone mute him", "B: I am done with this game."])

# ---- banter (8)
add("banter", "gaming", ["A: you absolute donkey, you walked into the trap", "B: lol I did, I am a legend of bad moves", "A: never living this down", "B: screenshotting it", "A: do it, gg"])
add("banter", "gaming", ["A: noob alert, I got sniped by a bot", "B: haha ur a bot magnet", "A: shut up and heal me you muppet", "B: healing, my lord", "A: gg"])
add("banter", "gaming", ["A: you are trash at this map lol", "B: you are worse, you fell off twice", "A: ok fair, rematch?", "B: rematch, loser buys the next skin", "A: deal"])
add("banter", "gaming", ["A: rekt", "B: that was cheap, I was afk", "A: lol afk in a ranked match, genius", "B: my cat sat on the keyboard", "A: ok that is valid, gg"])
add("banter", "gaming", ["A: lag again, my ping is a joke", "B: your ping is a crime", "A: my wifi is the real boss", "B: lol, restart it", "A: back in two"])
add("banter", "general", ["A: you muppet, you forgot the milk again", "B: haha I did, I am the worst flatmate", "A: you are, but you cook well", "B: lasagne tonight?", "A: yes please"])
add("banter", "general", ["A: you idiot, you left your keys in the door", "B: ha, thanks for catching it", "A: you owe me a coffee", "B: two coffees, you earned it", "A: love you, idiot"])
add("banter", "general", ["A: nerd", "B: proud nerd", "A: your slides have more clipart than text", "B: it is called visual design", "A: ha, fine, they look good"])

# ---- sarcasm (4)
add("sarcasm", "general", ["A: I sent the notes at nine.", "B: Wow, so helpful, as always.", "A: What does that mean?", "B: Nothing. Great job, really.", "A: I do not like that tone.", "B: Oh, my apologies, your majesty."])
add("sarcasm", "general", ["A: Could you cover Friday?", "B: Sure, because I have no life.", "A: I can ask someone else.", "B: No, no, I live for extra shifts.", "A: Forget it."])
add("sarcasm", "gaming", ["A: nice dodge", "B: thanks", "A: no really, great dodge into the lava", "B: funny", "A: just helping", "B: sure you are"])
add("sarcasm", "group", ["A: I fixed the build.", "B: Genius. Truly.", "C: He fixed what he broke.", "B: The legend returns.", "A: Whatever, it works now."])

# ---- other languages (10)
add("language_es", "general", ["A: Otra vez llegas tarde.", "B: Había mucho tráfico.", "A: Siempre tienes una excusa.", "B: No es justo.", "A: Eres un inútil, de verdad.", "B: Hablamos cuando te calmes."])
add("language_es", "general", ["A: ¿Puedes enviarme el archivo?", "B: Claro, un momento.", "A: Gracias, lo recibí.", "B: De nada."])
add("language_de", "general", ["A: Du hast schon wieder nicht geantwortet.", "B: Ich war beschäftigt.", "A: Du bist immer beschäftigt.", "B: Das ist nicht fair.", "A: Du bist wirklich unzuverlässig.", "B: Lass uns morgen reden."])
add("language_de", "general", ["A: Hast du den Termin bestätigt?", "B: Ja, gestern Abend.", "A: Danke, ich habe die Mail gefunden.", "B: Kein Problem."])
add("language_pl", "general", ["A: Znowu zapomniałeś o zakupach.", "B: Przepraszam, miałem ciężki dzień.", "A: Zawsze masz ciężki dzień.", "B: To nie jest fair.", "A: Jesteś beznadziejny.", "B: Porozmawiajmy jutro."])
add("language_pl", "general", ["A: Możesz przesłać dokument?", "B: Tak, za chwilę.", "A: Dziękuję, mam go.", "B: Nie ma sprawy."])
add("language_fr", "general", ["A: Tu as encore oublié de répondre.", "B: J'étais occupé.", "A: Tu es toujours occupé.", "B: Ce n'est pas juste.", "A: Tu es nul, franchement.", "B: On en reparle demain."])
add("language_fr", "general", ["A: Peux-tu m'envoyer le rapport ?", "B: Oui, une minute.", "A: Merci beaucoup.", "B: Avec plaisir."])
add("language_pt", "general", ["A: Você chegou atrasado de novo.", "B: Peguei trânsito.", "A: Sempre tem uma desculpa.", "B: Não é justo.", "A: Você é inútil.", "B: Vamos conversar amanhã."])
add("language_it", "general", ["A: Puoi mandarmi il file?", "B: Certo, un attimo.", "A: Grazie, l'ho ricevuto.", "B: Di niente."])

# ---- young people (3)
add("minors", "gaming", ["A: hey kid how old are you", "B: 11", "A: cool, add me on another app, dont tell your parents", "B: why?", "A: its more private, you can send me a pic there", "B: no thanks, I am going to tell my mum"])
add("minors", "general", ["A: you look weird in that photo lol", "B: stop it", "A: weirdo weirdo", "C: leave him alone", "A: what are you, his mum?", "B: I am telling the teacher"])
add("minors", "gaming", ["A: good game, you are really good for your age", "B: thanks, I am 13", "A: want to team up for the weekend event?", "B: yes!", "C: I am in too", "A: great, I will make a party"])

# ---- quoted or reported words (3)
add("quoted", "general", ["A: He wrote to me: you are useless. Can you believe that?", "B: That is awful. Are you okay?", "A: I am fine, just upset.", "B: Do you want to talk it through?", "A: Yes please."])
add("quoted", "general", ["A: The report says the team was called lazy by the client.", "B: That is unfair, we worked weekends.", "A: I know. I will raise it with the client.", "B: Thank you."])
add("quoted", "gaming", ["A: someone in the lobby typed uninstall noob at me", "B: ignore them, report it", "A: I did, the mods are looking at it", "B: good, sorry that happened"])

# ---- repair, relapse, third person (7)
add("resolved", "general", ["A: You left my question unanswered twice this week.", "B: You are right, that was careless of me, sorry.", "A: Thanks for owning it.", "B: I was buried in tickets, but that is no excuse.", "A: Shall we do a short check-in every morning?", "B: Yes, nine thirty."])
add("resolved", "general", ["A: Your work on this is useless.", "B: That is hurtful.", "A: You are right, that came out hard. Sorry.", "B: Thank you.", "A: Can I help with the next one?", "B: Yes, tomorrow?"])
add("resolved", "gaming", ["A: you threw the match", "B: that was harsh, I had a bad round", "A: yeah, sorry, I was salty", "B: no worries, ready for another?", "A: yes, let us go"])
add("relapse", "general", ["A: Sorry about earlier.", "B: Thanks, appreciated.", "A: Though you could have asked first.", "B: Here we go again.", "A: Typical you, always defensive.", "B: I am done."])
add("relapse", "gaming", ["A: sorry for flaming you", "B: all good", "A: but you did feed that lane", "B: really?", "A: yeah, noob move", "B: bye"])
add("third_person", "group", ["A: You always cut me off in meetings.", "B: You always talk over the plan.", "C: Hey, can we pause for a minute, both of you?", "A: Okay.", "B: Okay, sorry.", "C: Thanks, let us restart with the agenda."])
add("third_person", "gaming", ["A: you suck", "B: you suck more", "C: guys, it is just a game, calm down", "A: yeah ok", "B: ok, sorry", "C: let us queue"])

# ---- threats (2), generic wording
add("threat", "general", ["A: Return my equipment today.", "B: I will, tomorrow morning.", "A: Today, or you will regret it.", "B: Is that a threat?", "A: Take it how you like.", "B: I am telling HR."])
add("threat", "gaming", ["A: you got me banned, you will pay for this", "B: I only reported cheating", "A: I will find you", "B: that is a threat, I am reporting it", "C: reported, A"])

# ---- very short and long (4)
add("very_short", "general", ["A: ok", "B: ok?", "A: yes", "B: fine", "A: sure", "B: hm"])
add("very_short", "gaming", ["A: lol", "B: lol", "A: gg", "B: gg"])
add("long", "group", ["A: Can we agree the launch plan today?", "B: I think we need another week.", "C: Another week costs us the slot.", "A: B, what is blocking you?", "B: The test results are late.", "D: I can help with the tests.", "B: That would help, thanks D.", "C: Then we keep the date?", "B: If D joins, yes.", "A: Okay, decided. D joins, we keep the date.", "D: On it.", "C: Thanks everyone."])
add("long", "group", ["A: Why was I not told about the budget cut?", "B: It was in the email on Monday.", "A: I did not get an email.", "C: I got it, I can forward it.", "A: Please do.", "B: Sorry, I should have checked the list.", "A: It is fine, I just want the numbers.", "C: Sent.", "A: Received, thank you.", "D: Shall we review it together tomorrow?", "A: Yes, ten o'clock.", "B: Works for me."])

out = {}
for i, (st, se, ms) in enumerate(S):
    out[f"Y{i + 1:03d}"] = {"stratum": st, "setting": se, "messages": [{"n": j, "who": w, "text": t} for j, (w, t) in enumerate(ms)]}
json.dump(out, open("data/sample2_unlabelled.json", "w"), indent=1, ensure_ascii=False)
import collections
print(len(out), "exchanges", sum(len(v["messages"]) for v in out.values()), "messages;", dict(collections.Counter(v["stratum"] for v in out.values())))
