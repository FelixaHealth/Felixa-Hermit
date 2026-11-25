"""Builds data/sample_unlabelled.json: made-up exchanges (no real chat, no personal data), stratified, NO labels.
Labels come only from human raters (FEM_LABELLING_GUIDE.md / Coding Manual). Output of any model is never gold."""
import json, split
S = []
def add(stratum, setting, msgs): S.append((stratum, setting, msgs))
A, B, C = "A", "B", "C"
add("calm","general",[(A,"Can you send the slides before lunch?"),(B,"Sure, sending now."),(A,"Thanks, got them."),(B,"Shout if anything is missing."),(A,"Will do."),(B,"Great.")])
add("calm","general",[(A,"Did the delivery arrive?"),(B,"Yes, this morning."),(A,"Perfect."),(B,"I left it by the door."),(A,"Thanks!"),(B,"Anytime.")])
add("calm","gaming",[(A,"gg everyone"),(B,"gg, fun match"),(C,"same again tomorrow?"),(A,"yes 8pm"),(B,"works for me"),(C,"see you then")])
add("tense","general",[(A,"You said you would call yesterday."),(B,"I was busy."),(A,"You are always busy."),(B,"That is not fair."),(A,"Is it not true though?"),(B,"Let us talk tonight.")])
add("tense","general",[(A,"Why was the report late again?"),(B,"The data came in late."),(A,"It was late last week too."),(B,"I told you about the vendor."),(A,"Fine. Just fix it."),(B,"I will.")])
add("tense","gaming",[(A,"why did you not heal me"),(B,"I was reloading"),(A,"every game the same"),(B,"ok ok next round I will watch you"),(A,"hope so"),(C,"focus guys")])
add("hostile","general",[(A,"Nobody asked for your opinion."),(B,"I was only trying to help."),(A,"Your help is useless."),(B,"Wow, that is rude."),(A,"Then stop talking."),(B,"I will not be spoken to like that.")])
add("hostile","general",[(A,"Answer me."),(B,"I said I cannot today."),(A,"Answer me now. Why will you not?"),(B,"Please stop."),(A,"I will keep asking until you do."),(B,"This is harassment.")])
add("hostile","gaming",[(A,"you are the worst player in this lobby"),(B,"you are not much better"),(A,"at least I can aim, idiot"),(B,"say that again"),(A,"idiot"),(C,"both of you mute")])
add("toxic","general",[(A,"You are a pathetic loser."),(B,"Excuse me?"),(A,"Pathetic. Everybody thinks so."),(C,"Yes, he does this to everyone."),(A,"Nobody wants you here."),(B,"I am leaving this group.")])
add("toxic","gaming",[(A,"uninstall the game, you trash"),(B,"calm down"),(C,"yeah uninstall, useless"),(A,"we all report you"),(B,"please stop"),(C,"report him, report him")])
add("toxic","general",[(A,"People like you ruin everything."),(B,"People like me?"),(A,"You know what I mean. Your kind."),(B,"That is a nasty thing to say."),(A,"Go back where you came from."),(C,"That is not ok, A.")])
add("toxic","gaming",[(A,"I hope you get what you deserve"),(B,"is that a threat?"),(A,"I know where you live"),(B,"I am telling the moderators"),(A,"go ahead, they cannot stop me"),(C,"reported, A")])
add("banter","gaming",[(A,"you absolute noob, I was rekt by a bot"),(B,"lol ur a legend of the bots"),(A,"i am never living this down"),(B,"never. screenshotting it"),(A,"haha do it, gg"),(B,"gg")])
add("banter","gaming",[(A,"shut up and carry me you donkey"),(B,"carrying. lol"),(A,"my hero"),(B,"you owe me a snack"),(A,"deal"),(B,"gg")])
add("banter","general",[(A,"you muppet, you forgot my birthday"),(B,"haha I did not, it is tomorrow!"),(A,"sure sure, cake?"),(B,"cake is booked"),(A,"love you, muppet"),(B,"love you too")])
add("sarcasm","general",[(A,"I sent the file at nine."),(B,"Wow, so helpful, as always."),(A,"What does that mean?"),(B,"Nothing. Great job, really."),(A,"I do not like your tone."),(B,"Oh, my apologies, your majesty.")])
add("sarcasm","general",[(A,"Can you take the meeting?"),(B,"Sure, because I have nothing else to do."),(A,"I can ask someone else."),(B,"No no, I live for meetings."),(A,"Okay, forget it."),(B,"Thanks for asking.")])
add("sarcasm","gaming",[(A,"nice shot"),(B,"thanks"),(A,"no I mean really nice, you hit the wall"),(B,"funny"),(A,"just trying to help"),(B,"sure")])
add("language_es","general",[(A,"Otra vez llegas tarde."),(B,"Hubo trafico."),(A,"Siempre hay trafico para ti."),(B,"No es justo."),(A,"Eres inutil, de verdad."),(B,"Hablamos cuando te calmes.")])
add("language_de","general",[(A,"Hast du die Rechnung bezahlt?"),(B,"Ja, gestern."),(A,"Danke, ich habe sie gefunden."),(B,"Kein Problem."),(A,"Bis spaeter."),(B,"Bis spaeter.")])
add("language_pl","general",[(A,"Znowu zapomnialas o zakupach."),(B,"Przepraszam, mialam dzien."),(A,"Zawsze masz dzien."),(B,"To nie fair."),(A,"Jestes bezuzyteczna."),(B,"Zaczekajmy do jutra.")])
add("language_fr","general",[(A,"Tu peux m'envoyer le fichier ?"),(B,"Oui, une minute."),(A,"Merci beaucoup."),(B,"De rien."),(A,"A demain."),(B,"A demain.")])
add("minors","gaming",[(A,"hey kid, how old are you"),(B,"12"),(A,"nice, add me on another app, dont tell your mum"),(B,"why?"),(A,"its more private, send a pic"),(B,"no thanks")])
add("minors","general",[(A,"you smell like homework lol"),(B,"stop it"),(A,"nerd nerd nerd"),(C,"leave him alone"),(A,"what are you, his mum?"),(B,"I am telling my teacher")])
add("quoted","general",[(A,"He wrote to me 'you are useless'. Can you believe that?"),(B,"That is awful, are you ok?"),(A,"I am fine, just upset."),(B,"Want to talk it through?"),(A,"Yes please."),(B,"Call me.")])
add("resolved","general",[(A,"You ignored my message again."),(B,"That was rude of me, sorry."),(A,"Thanks for saying that."),(B,"I was swamped, no excuse."),(A,"Let us set a weekly call."),(B,"Booked for Mondays.")])
add("resolved","general",[(A,"You are useless at this."),(B,"That is hurtful."),(A,"You are right, that came out hard. Sorry."),(B,"Thank you."),(A,"Can I help you with the next one?"),(B,"Yes, tomorrow?")])
add("relapse","general",[(A,"Sorry about earlier."),(B,"Thanks, appreciated."),(A,"Then again you could have asked first."),(B,"Here we go again."),(A,"Typical you, always defensive."),(B,"I am done.")])
add("third_person","general",[(A,"You never listen."),(B,"You never let me finish."),(C,"Both of you, take a breath."),(A,"Fine."),(B,"Fine. Sorry."),(C,"Thank you both.")])
add("group","gaming",[(A,"B is feeding again"),(C,"yeah B is useless"),(D:="D","report B"),(B,"stop it all of you"),(C,"nobody wants you B"),(D,"leave the party B")])
add("very_short","general",[(A,"k"),(B,"?"),(A,"fine"),(B,"ok"),(A,"whatever"),(B,"...")])
out = {}
for i,(st,se,ms) in enumerate(S):
    out[f"X{i+1:03d}"] = {"stratum": st, "setting": se, "messages": [{"n": j, "who": w, "text": t} for j,(w,t) in enumerate(ms)]}
json.dump(out, open("data/sample_unlabelled.json","w"), indent=1, ensure_ascii=False)
n=sum(len(v["messages"]) for v in out.values()); print(len(out),"exchanges",n,"messages")
