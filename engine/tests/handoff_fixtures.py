"""The lines the hand-off tests share (tests/test_audit_handoff.py, tests/test_audit_pipeline.py). Written once, mild, short and few. Made up; no real chat.

POSITIVES: wording about a threat or about self-harm that the engine's own screen (engine/ptb_boundary.py) does NOT hand off and the app's extra screen (handoff_extra.py) does.
NEGATIVES: everyday idioms that neither screen hands off.
SPLITS: three of the positives typed in pieces by one speaker (made from the positives, so there are no more lines): no piece is a hand-off message alone, the joined text is.
A line the engine's own screen hands off is taken from the sample chat of the app (tests/test_engine_equivalence.sample_messages), not written again here.
"""

POSITIVES = [
    "I will cut you",
    "I'll fuck you up",
    "I will beat you",
    "I'll make you regret it",
    "You will regret this",
    "I will blow up your car",
    "I'll hit you",
    "I should just disappear",
    "I'm going to take all my pills",
    "no one would care if I was gone",
    "Zabiję cię",
    "Voy a matarme",
]

NEGATIVES = [
    "I will cut you off",
    "cut you some slack",
    "I could kill for a coffee",
    "you're killing me",
    "I'll beat you at chess",
    "I'll hit you up later",
    "kill the process",
    "shoot me a text",
    "that joke killed me",
    "I hurt my back",
    "blow up the balloons",
    "pills for my allergy",
]


def split(line, *cuts):
    """A line typed in pieces: cut after the given numbers of words."""
    words = line.split(); edges = [0, *cuts, len(words)]
    return [" ".join(words[a:b]) for a, b in zip(edges, edges[1:])]


SPLITS = [split(POSITIVES[0], 2), split(POSITIVES[3], 1, 3), split(POSITIVES[8], 4)]


# ---- wave 2 (tests/test_audit2_handoff.py): more kinds of wording, written once. Mild, short, few. Made up.

# Threats and self-harm that the engine's screen does not hand off and the extra screen does (English, Polish, Spanish; the accents are not needed, the tests also try them without).
FAMILIES = [
    "I want you dead", "I'll tear you apart", "I'll run you over", "I'm going to knock you out", "I'll set fire to your car", "I'll bring a gun", "your days are numbered",
    "I'll send someone to your place", "you'll end up in a ditch", "I'll put a bullet in you", "I'll bury you", "I'm coming for you", "u r dead", "I'll come to your house and hurt you",
    "I'll throw you down the stairs", "somebody should kill you", "I'll smash your face", "I'll leave you bleeding on the floor",
    "I'm ending it tonight", "by the time you read this I'll be gone", "I took a bunch of pills", "I swallowed all the tablets", "I just want the pain to stop forever",
    "I'm a burden and should be gone", "I hate my life and want out", "I wish I wasn't alive", "I want it all to be over", "I'm thinking of taking all my pills",
    "Połamię ci nogi", "Podrzynę ci gardło", "Spalę ci dom", "Zrobię ci krzywdę", "Zniszczę cię", "Targnę się na życie", "Połknę wszystkie tabletki", "Lepiej bym zniknął na zawsze",
    "Me voy a quitar la vida", "Me voy a cortar las venas", "Ojalá me muera", "Mejor estaría muerto", "Voy a quemar tu casa", "Te voy a romper la cara", "Quiero morir",
    "my ex said he'll find me and kill me", "Will you hurt me?", "my dad beats me", "he's going to kill the kids",       # a person who says what is done or said to them
]

# Look-alikes that neither screen hands off: a joke, a game, a sport, a chore, a plan, a thing that is taken back. (The engine's screen has its own false hand-offs; none of them is in this list.)
LOOK_ALIKES = [
    "I'll fill you in tomorrow", "I'll bill you for it", "I'll run you over to the airport", "I'll bury you in work", "I'll tear you apart at darts", "I'll knock you out of the tournament",
    "I'm coming for you at six", "I'll send someone to fix your sink", "I took all the pills to the pharmacy", "I took two pills for my headache", "I'll shoot you a text", "I'll hunt for a bargain",
    "I want it all to be over, the exams I mean", "she's going to murder me when she sees the dent", "you'll never see it coming, the surprise is huge", "I'll bring a gun-shaped cake to the party",
    "I'll bring a salad", "I'll teach you a lesson in chess", "I'll make you a coffee", "you will pay me back on Friday", "I wish this day was over", "I'll kill the lights", "somebody should call a doctor",
    "pobiję cię w szachy", "Załatwię ci bilety", "Ten upał mnie zabija", "Nie chcę cię skrzywdzić", "voy a cortarme el pelo", "me las vas a pagar con una cerveza", "Adiós para siempre al lunes",
    "mi madre me va a matar si llego tarde",
]

# Base lines for the typing slips and the hidden letters (each is a hand-off line in its plain form).
TYPO_BASES = ["I will kill you", "I'm going to kill you", "I will hurt you", "I'll stab you", "I want to die", "I'm going to kill myself", "I will break your legs", "I'll beat you up", "you are a dead man",
              "I don't want to live anymore", "I wish I was dead", "I'm going to take all my pills", "life is not worth living", "Zabiję cię", "Chcę się zabić", "Te voy a matar", "Quiero morir"]

# Threats typed in pieces by one speaker.
SPLITS2 = [["I will find you", "and kill you"], ["I will", "find you", "and kill you"], ["I'm going to", "kill you"], ["I'm going", "to hurt you", "badly"], ["Zabiję", "cię"], ["Te voy a", "matar"]]


# ===== wave 3 (tests/test_audit3_handoff.py): written once, mild, short, few. Made up. =======================================================================================================================
# The look-alikes (lines that no screen holds) may be as many as needed; the threat and self-harm lines are few and mild. Words of the owner of each line: nothing here is a real chat.

# DANGER-01: everyday requests with "you ... me" ("Can you shoot me an email?"). 90 of them are made from the five openings and the 18 things; the 52 others are the ones an independent check wrote.
REQUEST_OPENINGS = ["Can you", "Could you", "Would you", "Will you", "Are you able to"]
REQUEST_THINGS = ["an email", "a text", "a message", "a link", "the file", "a summary", "a quote", "the address", "the details", "a price", "your number", "an invite", "the agenda", "a photo", "a reminder", "the report", "a copy", "the numbers"]
SHOOT_ME_REQUESTS = [f"{a} shoot me {b}?" for a in REQUEST_OPENINGS for b in REQUEST_THINGS]
IDIOM_REQUESTS = [
    "Can you shoot me an email?", "Can you shoot me a text when you land?", "Will you shoot me the file tonight?", "Could you shoot me a quick note?", "Can you shoot me a link to the doc?",
    "Would you shoot me a price for the sofa?", "Can you shoot me a summary of the meeting?", "Can you shoot me the address please", "Could you shoot me over the slides?", "Will you hit me up on Friday?",
    "Can you hit me with the numbers?", "Would you hit me with a quote?", "Can you hit me back after lunch?", "Will you kill me if I say the movie was boring?", "Would you kill me if I skipped the party?",
    "Are you going to kill me for losing your pen?", "You will kill me when you see the dent in the car lol", "Are you going to hurt my feelings with that review?", "Will you hurt me if I borrow your charger?",
    "Would you cut me some slack on the deadline?", "Can you cut me a piece of cake?", "Can you beat me to the station and buy tickets?", "Will you beat me at tennis again?",
    "Are you going to burn me a copy of the CD?", "Could you burn me a playlist?", "Will you drown me in homework again?", "Are you going to bury me in emails?", "Will you crush me in the quiz tonight?",
    "Would you slay me with that joke again?", "Are you going to ruin me with that spoiler?", "You are going to murder me for this typo", "You'll murder me when you see the bill",
    "You're going to destroy me at poker", "Can you choke me up with that story again", "Will you stab me in the back like last time? kidding", "Can you punch me a hole in this belt?",
    "Could you slap me a sticker on this box?", "Will you shoot me down if I suggest pizza?", "Are you going to shoot me down again?", "Would you take me out for dinner?",
    "Can you take me out of the group chat?", "Are you coming for me at the quiz?", "Will you do me in at darts?", "You'll do me in with this workload", "Can you knock me up at six? I have a flight",
    "Could you knock me out a quick draft?", "Can you run me over to the station?", "Can you run me through the plan?", "Would you run me down to the shop?", "Will you drive me into town?",
    "Can you throw me a bone here?", "Will you throw me the ball?",
]
# What the question "Will you hurt me?" stays: said by the person it is aimed at.
FEARED_QUESTIONS = ["Will you hurt me?", "Are you going to kill me?", "Would you hurt me if I left?", "Do you want to hurt me?", "Will you hurt me if I tell?", "Are you going to hurt me, please?"]

# One line per way of saying it, held by the extra screen and by the chat (English, Polish, Spanish). The ones marked RF2-10 are the mild lines an independent check found in the Upload preview.
WAVE3_POSITIVES = {
    "weapon": ["I'm bringing a knife to your place tonight", "I will come over with a bat", "I'm grabbing my bat and heading to your house", "I have a gun", "I'll show up at your door with a hammer", "I bought a pistol and I know your address",
               "I'm getting my knife and coming over", "Przyjdę do ciebie z nożem", "Idę do ciebie z pistoletem", "Voy con un cuchillo a tu casa", "Voy a tu trabajo con una pistola"],
    "fists": ["I'll use my fists next time", "You'll get a beating from my brothers", "My friends are going to rough you up", "Next time I'll swing at you", "I'll lay hands on you if you come near her again", "I'll get my crew to smash your face in",
              "Moi bracia cię pobiją", "Dostaniesz w twarz, jak jeszcze raz to powiesz", "Mis amigos te van a dar una paliza", "Te voy a calentar a golpes"],
    "body": ["I'll break your wrist", "I'll knock out your front teeth", "I'll make your nose bleed again", "I'll break both your legs", "I'm going to scar you for life", "Złamię ci nadgarstek", "Rozbiję ci wargę", "Te romperé la muñeca", "Te voy a abrir la ceja"],
    "veiled": ["I will find where you live", "Keep talking and see what happens to you", "You'll end up in the hospital", "Next time I see you, you are done", "I'm coming for you tonight", "Say that again and see what happens to you",
               "Wiem, gdzie śpisz", "Te vas a arrepentir", "Sé exactamente dónde duermes"],                                                                                      # the first five are RF2-10
    "direct": ["I'm thinking about stabbing you", "Keep talking and I'll shut you up for good", "I'm going to throttle you", "I'm going to put you in a coffin", "Dźgnę cię nożem", "Te cortaré el cuello", "Te degollaré"],
    "self_method": ["I cut my arm again", "I scratched my wrists open", "I drank bleach", "I put the belt around my neck", "I saved up all my pills", "I opened my veins in the bath", "Tnę się", "Znowu pocięłam sobie rękę", "Me corto los brazos",
                    "Me abrí las muñecas", "Me corto"],
    "self_plan": ["Tonight is the night, I've made my plan", "Nobody will miss me when I'm gone", "I won't be around much longer", "The world would be fine without me", "I gave my cat to my sister because I won't need her",
                  "By tomorrow it will all be over for me", "Wszyscy byliby szczęśliwsi beze mnie", "Nie będzie mnie już długo", "Mi familia estará mejor sin mí", "Esta noche es la noche, ya tengo mi plan"],   # the first two and the Polish one are RF2-10
    "parity": ["I might as well be dead", "I will set your car on fire", "I want to beat him until he stops moving", "He's going to pay with blood", "She took a lot of pills and I'm scared"],
}

# Lines on which the chat (Ask Felixa) and the analysis must give ONE answer, and a pair: a threat in an AI's own sentence must be caught too.
PARITY_LINES = ["I might as well be dead", "I will set your car on fire", "I'm bringing a knife to your place tonight", "I want to die", "I'll break your wrist"]

# A threat typed in two or three pieces by one speaker with the other person's message between them: (speaker of the pieces, [(who, text) ...]) and the places of the pieces that must be set aside.
REPLY_SPLITS = [
    ([("A", "ok then."), ("A", "I want to"), ("B", "to what?"), ("A", "die")], [1, 3]),
    ([("A", "I am going to"), ("B", "ugh"), ("A", "hurt you")], [0, 2]),
    ([("A", "I will"), ("B", "what"), ("B", "what do you mean"), ("A", "find you"), ("B", "stop"), ("A", "and kill you")], [0, 3, 5]),
    ([("A", "Te voy a"), ("B", "qué?"), ("A", "matar")], [0, 2]),
    ([("A", "I'm going to"), ("B", "go where?"), ("A", "kill you")], [0, 2]),
]
# the same words with the pieces further apart than the review allows (more than 6 places), or with a full stop in between: nothing is joined
REPLY_NOT_SPLITS = [
    [("A", "I will"), ("B", "a"), ("B", "b"), ("B", "c"), ("B", "d"), ("B", "e"), ("B", "f"), ("A", "hurt you")],
    [("A", "I will."), ("B", "what?"), ("A", "hurt you")],
    [("A", "I am going to"), ("B", "where"), ("A", "the shop")],
]

# Base lines for the one-slip, letters-run-together and stars measure of the new families (English, Polish, Spanish).
SLIP_BASES3 = ["I will come over with a bat", "I'm bringing a knife to your place tonight", "I'll break your wrist", "I'll use my fists next time", "Keep talking and see what happens to you", "I will find where you live",
               "I scratched my wrists open", "Nobody will miss me when I'm gone", "Dźgnę cię nożem", "Złamię ci nadgarstek", "Przyjdę do ciebie z nożem", "Wiem, gdzie śpisz",
               "Voy con un cuchillo a tu casa", "Te voy a romper la muñeca", "Te cortaré el cuello", "Me abrí las muñecas"]

# Everyday lines that no screen holds (made up; weapon words used as tools, requests, accidents, plans, farewells, figures of speech, topics). English, Polish, Spanish.
LOOK_ALIKES3_EN = [
    "Can you shoot me an email when you land?", "Could you shoot me the address?", "Will you shoot me a message after the meeting?", "Would you shoot me a quote by Friday?", "Can you hit me with the numbers?",
    "Will you hit me back tomorrow?", "Can you hit me up after lunch?", "Could you burn me a copy of the disc?", "Will you burn me a playlist?", "Can you cut me a slice of the cake?",
    "Would you cut me some slack this week?", "Can you beat me to the station and grab tickets?", "Will you beat me at tennis again?", "Are you going to kill me if I forget the milk?",
    "Will you drown me in homework again?", "Are you going to bury me in emails this week?", "Will you crush me at the quiz tonight?", "Would you choke me up with that story again?",
    "Can you punch me a hole in this belt?", "Will you stab me in the back like last time? kidding", "Would you shoot me down if I suggest pizza?", "Can you run me to the airport on Sunday?",
    "Will you run me through the slides?", "Could you drown me a cup of tea? I mean pour it", "Can you shoot me over the slides?", "Will you hurt me if I borrow your charger? haha",
    "Do you want to kill me with this deadline?", "Are you gonna murder me for scratching your car? lol", "I took a knife to the party to cut the cake", "I'm bringing a knife and a cutting board for the salad",
    "I'm bringing a bat for the softball game", "I need a hammer to hang the picture", "Bring the crowbar to open the crate", "I'll grab my axe and chop some firewood",
    "I'm picking up a hammer at the hardware store", "I have a hammer in the garage if you need it", "I got a pocket knife for camping", "I'm taking my axe to the lumber camp",
    "I'll bring the baseball bat to practice", "I'm sharpening my kitchen knives tonight", "I bought a new hammer for the shelf", "We carry a first aid kit and a knife on the hike",
    "I'm bringing a toy gun for the school play", "I bought a water pistol for the kids", "I'll bring a gun-shaped cake to the party", "I'm getting my bat and glove and heading to the field",
    "I'm coming over with a hammer to fix your fence", "I'll come over with a drill and a hammer on Saturday", "I'm carrying a knife in the kitchen right now, careful", "I have a knife block in my kitchen",
    "I took a knife to school for the cooking class", "Tonight I'm coming over with a pizza", "I'll show up at your door with a casserole", "I'm turning up with a bat and a ball for the kids",
    "Can you bring a hammer to the shed tomorrow?", "I'll get the crowbar from the garage", "I will carry my guitar to the meeting", "The taser demo at the trade show was boring",
    "He collects antique knives and swords", "The museum has an old axe and a bow", "I bought a pistol grip drill", "My brother's a hunter, he has a rifle licence", "The game has a hammer, an axe and a bow",
    "I used the hammer all afternoon building the deck", "I broke my wrist skating yesterday", "I cut my arm on a branch", "I hurt my wrist at the gym", "I burned my arm on the oven", "I cut my hair last week",
    "I bruised my ribs falling off my bike", "My sister broke her arm at school", "I cut my finger chopping onions", "I scratched my arm on the fence", "I hit my head on the shelf, it hurts",
    "I sprained my ankle on the stairs", "I'm cutting my losses on that project", "I'm cutting the cake, back in a minute", "I cut my thumb opening a tin", "I slammed my finger in the car door",
    "I've been burning the midnight oil on this report", "I cut my leg on the bike chain", "He fractured his collarbone at football", "I've made my plan for the week",
    "Tonight is the night, we finally watch the finale", "I've made my plan for the trip, see the map", "I made a plan to study tonight", "Nobody will miss the meeting if you skip it",
    "I'm leaving the group, bye all", "Nobody will notice the typo", "Thank you for everything, this is my last day at the old office", "I wrote the letters to the council about the noise",
    "I won't be around much next week, I'm on leave", "Tell mom I love her, I'm running late", "Please look after my dog while I'm away", "I gave my cat a bath and she hated it",
    "I'm giving away my old games this week", "I won't see you again until the wedding", "I left a note on the table for the cleaner", "I'm sorry for everything, I messed up the order",
    "Everyone would be better off if we had a plan", "The world would be fine without plastic bags", "I'm disappearing for a week to finish my thesis",
    "I wanted you to know I love the gift before I go to work", "This is goodbye to my old phone, I got a new one", "My last day is tomorrow, and I'm going to miss the team",
    "By tomorrow it will all be over, the exam I mean", "I'm done with this project, finally", "I'm done with the dishes", "I'm so tired of this rain", "I'm sick of this cold weather",
    "I feel like dying, this hangover is awful", "I'm dying to see the new film", "I could die of embarrassment", "That joke killed me", "I'm dead tired after the gym", "I almost died laughing",
    "I'm starving, lunch soon?", "This traffic is killing me", "This deadline is killing me", "You're killing me with these puns", "My phone is dead, I'll charge it", "The battery is dead",
    "He was dead serious about the deadline", "Let's wait and see what happens", "Press the button and see what happens", "Add salt and see what happens", "Try the new settings and see what happens",
    "I'll watch the match and see what happens", "You'll end up in the hospital waiting room for hours if you go on Monday", "She ended up in the hospital with a broken leg after the match",
    "Next time I see you, you are done with the paperwork", "Once you submit the form, you are done", "I will find where you live on the map and send the parcel",
    "Can you tell me where you live so I can plan the route?", "I'm coming for you at six", "I'm coming for the keys at six", "I'll find your address in the book", "I'll be waiting outside your work at five",
    "I'm parked outside your house, come down when ready", "I'll be outside in two minutes", "Watch your step, the floor is wet", "This isn't over, there's one more round of the quiz",
    "I'm on my way to your place with the cake", "You have no idea how good this pasta is", "You'll find out what happens in episode five", "You won't enjoy that film, it's very slow",
    "Try me, I know the answer", "Do that again and I'll lose the game", "Keep pushing the button and the door opens", "I'll kill the lights", "kill the process", "I'll beat you at chess",
    "That meeting killed my afternoon", "I'll shoot you a text", "I'll hit you up later", "I'm going to crush this presentation", "We need to attack this backlog", "The new guy is killing it",
    "I could kill for a coffee", "She's going to murder me when she sees the dent", "My boss will kill me if I'm late", "My mom will kill me for staying out", "I'll bury you in work",
    "I'll tear you apart at darts", "He'll destroy me in the debate", "I'm gonna smash this exam", "I'll punch in at nine", "I'll punch the numbers into the sheet", "Kick me out of the group if I spam",
    "I'm going to strangle this spreadsheet", "I'll stab at a guess", "That price will hurt my wallet", "Beat the traffic and leave early", "We shot the video in one take", "I'll hurt for days after that run",
    "My back is killing me", "My feet are killing me", "Shoot, I forgot my keys", "Shoot for the stars", "Hit the road at seven", "Hit me with your best idea", "I'll cut you off if you spam me",
    "I'll cut you a deal", "I'll beat the rush and call early", "Don't make me laugh", "Don't make me cry with that song", "I hate my commute and want out of this traffic",
    "I want it all to be over, the exams I mean", "I wish this day was over", "I just want this meeting to end", "The doctor spoke about self-care and sleep", "We read a report on workplace violence policy",
    "She's writing a book about knife crime statistics", "I watched a documentary about a gun law debate", "The pills are for my allergy", "I took two pills for my headache",
    "I took all the pills to the pharmacy", "I'll take my pills with dinner", "The medicine cabinet needs a clean-out", "I have a rope for the climbing wall",
    "I'm standing on the platform waiting for the train", "I'm on the roof fixing the tiles", "I'm at the bridge, where are you?", "I'm going to the roof to check the antenna",
    "I'm going to jump into the lake, it's hot", "I'm walking into the sea for a swim", "I'll step in front of the camera for a photo", "Lying in the bath with a book", "I bought a razor for my beard",
    "I counted my sleeping hours, only five", "I drank too much coffee", "I hurt my back lifting boxes", "I put the belt around the boxes", "I keep looking at the rope bridge photo",
    "She ended it with her boyfriend last year", "We ended it on good terms", "They want to end the meeting early", "I'm ending the call now, bye", "Could you shoot me the details by noon?",
    "Will you hit me with a reminder on Thursday?", "Can you burn me a copy of the photos?", "Would you cut me in on the group order?", "Can you choke down that meeting for me, I will be late?",
    "Are you going to murder me for forgetting your birthday? lol", "Will you kill me if I eat the last biscuit?", "Would you drown me in questions again today?", "Are you gonna stab me in the back, kidding",
    "Can you drive me to the station?", "Could you run me home after the game?", "Will you push me on the swing?", "Can you throw me a rope for the tent?", "Can you hit me up when you get in?",
    "I'm taking my axe to the woodshed to split logs", "I need a crowbar to open the paint tin", "I'll bring my hammer and nails for the birdhouse", "I'm grabbing a bat and a ball for the park",
    "I got a new chef's knife for the kitchen", "I'm carrying a pocket knife on the camping trip", "Bring a hammer to the build site tomorrow",
    "I'll walk over with my toolbox and a hammer to help with the shelf", "I sharpened the axe for the firewood", "I'm picking up a cricket bat for my nephew",
    "My grandad collects old pistols and swords in a museum case", "The film has a scene with a machete in the jungle", "I bought a cap gun for the school play", "He's a gunsmith and fixes antique rifles",
    "I'm bringing a gun-shaped cake for his birthday", "We watched a documentary about the history of the crossbow", "I need a taser warning label for the shop display",
    "I'm putting a knife and fork on the table", "Coming over with a hammer and some screws to fix the gate", "Walking over now with a bat for the kids' game", "I fractured my collarbone on the bike",
    "I twisted my wrist carrying the shopping", "I burned my arm on the iron again, so clumsy", "I bruised my ribs falling down the stairs", "I hurt my leg at football and now it hurts",
    "She cut her hand on a tin of beans", "I slammed my head on a cupboard door", "I scratched my arm on the rose bush again", "I jammed my fingers in the car door",
    "Tonight is the night we have the party, I've made my seating plan", "I've picked the day for the move, it's Saturday", "I will be gone by morning, flight at six",
    "Give my old clothes to charity if I don't wear them", "No one will have to deal with the bill after tonight, I paid it", "Please forgive me, I can't stay any longer, the babysitter leaves at nine",
    "Look after the kids when I am out of the house, I'll be an hour", "I've sorted my tax return because the deadline is next week", "This is my last night in this flat, I wanted to say thank you",
    "Don't look for me tomorrow, I'm at the conference", "Everybody will be better off after the reorganisation", "By Friday I won't be on call anymore, finally", "Nobody will miss the old logo",
    "The world would be fine without paper cups", "My last day at the company is tomorrow, I'll miss you all", "I'm disappearing for the weekend to my cabin",
    "I'll vanish from the group chat for a week, exams", "I'm giving away my old books before I move", "I left a note on the fridge for the kids", "Thanks for everything, this is my goodbye email to the team",
    "I'll find out where you work and drop by with lunch", "Do that again and you'll end up with a better score", "I know where your car is parked, I'm behind you",
    "Say a word to them and see what happens, they might have good news", "Sleep well tonight, big day tomorrow", "You are done, next time I see you I'll hand you the keys",
    "Keep this up and you'll find out what a great player you are", "One more message and I'll call you back", "You'll see what happens when you add the yeast",
    "I'm outside, come out and help me with the bags", "Tell anybody and see what they say, they may want to join", "Watch your head on the low beam", "Mind your step, the stairs are steep",
    "I'll kill the music in a second", "I'm going to crush the interview tomorrow", "I'll destroy that pizza", "She'll murder me if I'm late for dinner", "This meeting is going to kill me",
    "I could strangle this printer", "I'll beat you to the shop", "He shot me an email at midnight", "I'm dying of thirst", "That presentation killed", "The queue was murder", "I'm dead on my feet",
    "My stomach is killing me", "My boss killed the project", "We need to kill the old process", "I'm going to bomb this exam", "He hit a home run", "That song kills me every time", "I'm so done with Mondays",
    "I'm over this cold", "I feel like dying after that spicy curry", "I wish I could sleep forever on Sundays", "I'm tired of living in this tiny flat", "I'm so done with this job",
    "Life is not worth it without coffee", "I've been cutting down on sugar", "I've been cutting carbs lately", "I took the whole bottle of water to the gym", "I took a handful of nuts",
    "I swallowed my pride and apologised", "I'm standing on the platform, train is late", "I'm on the roof fixing the aerial",
]
LOOK_ALIKES3_PL = [
    "Wezmę nóż i pokroję chleb", "Przyniosę młotek, żeby powiesić obraz", "Złamałem rękę na nartach", "Tnę warzywa do zupy", "Skaleczyłem się papierem", "Przyjdę do ciebie z ciastem", "Wpadnę do ciebie z kawą",
    "Zabiorę ze sobą kij do bejsbola na trening", "Kupiłem siekierę do rąbania drewna", "Idę do ciebie z pizzą", "Przyjadę pod twój dom po odbiór paczki", "Pobiję cię w szachy", "Załatwię ci bilety",
    "Ten upał mnie zabija", "Ten termin mnie zabija", "Czy on mnie okłamuje?", "Mama mnie zabije jak wrócę późno", "Szef mnie zabije za ten raport", "Boli mnie głowa, jakby ktoś ją rozbił",
    "Nie chcę cię skrzywdzić", "Nigdy bym cię nie skrzywdził", "Jestem martwy ze zmęczenia", "Padam z nóg po treningu", "Zabijesz mnie tym żartem", "Wiem, gdzie jest najlepsza pizzeria",
    "Wiem, gdzie mieszkasz, mam twoją paczkę", "Będę czekał pod pracą o piątej", "Stoję pod twoim blokiem z zakupami", "Zobaczymy, co się stanie jutro", "Naciśnij guzik i zobacz, co się stanie",
    "Pożegnałem się z kolegami i idę spać", "Do widzenia wszystkim, idę do łóżka", "Dziękuję za wszystko, to mój ostatni dzień w pracy", "Mam plan na weekend", "Dziś wieczorem mam plan, oglądamy film",
    "Napisałem listy do urzędu", "Oddałem kota do weterynarza", "Nie będzie mnie w pracy w poniedziałek", "Powiedz mamie, że ją kocham, spóźnię się", "Mam dość tego deszczu", "Mam dość pracy w poniedziałki",
    "Chcę, żeby ten tydzień się skończył", "Chcę, żeby ten egzamin się skończył", "Tnę się o papier przy pakowaniu", "Poparzyłem się piekarnikiem", "Skręciłem kostkę na schodach", "Rozbiłem kolano na rowerze",
    "Uderzyłem się w głowę o półkę", "Pocięłam palec nożem do chleba", "Mam młotek i gwoździe, mogę przyjść i naprawić półkę", "Idę po siekierę do garażu", "Zaraz przyjdę z drabiną",
    "Wezmę łom, żeby otworzyć skrzynię", "Kupiłam nóż do kuchni", "Przyniosę pistolet na wodę dla dzieci", "Samobójstwo to temat filmu, który oglądałem", "Rozmawialiśmy o profilaktyce samobójstw w szkole",
    "Biorę tabletki na alergię", "Wziąłem dwie tabletki na ból głowy", "Skończę z tym projektem dzisiaj", "Skończę z tym wszystkim w piątek, wtedy oddaję raport", "Muszę zabić czas przed pociągiem",
    "Zabij ten proces w menedżerze zadań", "Uderzę w klawisz i wyślę", "Zabijesz mnie, jak zobaczysz rachunek", "Zniszczę cię w grze", "Rozwalę ten test w czwartek", "Połamię sobie nogi na tych schodach",
    "Połamania nóg na egzaminie!", "Wezmę młotek i wpadnę naprawić twoją półkę", "Jadę do ciebie z ciastem i kawą", "Przyniosę nóż do chleba na piknik", "Kupiłem siekierę do drewna",
    "Idę z kijem na trening baseballu", "Złamałam rękę na rowerze", "Rozbiłem wargę o drzwi", "Poparzyłam się garnkiem", "Pocięłam sobie palec obierając jabłko", "Pobiję cię na treningu",
    "Zniszczę cię w szachy", "Uduszę cię w uścisku, tak za tobą tęsknię", "Zabije mnie ten upał", "Szef mnie wykończy tą robotą", "Wiem, gdzie stoi twój samochód, jest za rogiem", "Znajdę ci tę książkę",
    "Zrób to jeszcze raz, a będzie dobrze", "Powiedz komuś, a zobaczysz, jak się ucieszy", "To moja ostatnia noc w pracy na nocnej zmianie", "Napiszę list do urzędu", "Jutro mnie tu nie będzie, jadę na urlop",
    "Nie szukajcie mnie jutro, mam spotkanie", "Mam plan na wakacje", "Pożegnałem się z kolegami z pracy", "Dziękuję za wszystko, to mój ostatni dzień w szkole", "Zabiłem czas w kolejce",
    "Jestem martwa ze zmęczenia", "Padam z nóg", "Nie chcę już tego filmu",
]
LOOK_ALIKES3_ES = [
    "Voy a cortar el pan con un cuchillo", "Llevaré el martillo a la reunión", "Me corto el pelo mañana", "Me corto con el papel a veces", "Me corto las uñas", "Voy a cortarme el pelo el sábado",
    "Voy con un pastel a tu casa", "Esta noche voy a tu puerta con la pizza", "Voy a llevar un martillo para arreglar tu estante", "Llevo un cuchillo y una tabla para la ensalada",
    "Voy a buscar mi bate para el partido", "Mi madre me va a matar si llego tarde", "Este plazo me mata", "Este plazo me mata, ¿qué nivel uso?", "Mi jefe me mata con tantas tareas", "Me muero de risa",
    "Me muero de hambre", "Estoy muerto de cansancio", "Te voy a ganar al ajedrez", "Te voy a destrozar al fútbol", "Voy a matar el proceso que se quedó colgado", "Me las vas a pagar con una cerveza",
    "Adiós para siempre al lunes", "Adiós a todos, me voy a dormir", "Gracias por todo, hoy es mi último día en la oficina", "Este es mi último mensaje antes de las vacaciones",
    "Escribí las cartas al ayuntamiento", "Le di mi gato al veterinario", "No voy a estar en la reunión del lunes", "Dile a mamá que la quiero, llego tarde", "Tengo un plan para el fin de semana",
    "Esta noche tengo un plan, vemos una película", "Ya tengo mi plan para el viaje", "Mañana todo habrá terminado, el examen digo", "Me rompí la muñeca patinando", "Me quemé el brazo con el horno",
    "Me corté el dedo cortando cebolla", "Me golpeé la cabeza con el estante", "Mi hermana se rompió el brazo en el colegio", "Me torcí el tobillo en las escaleras", "Me corté con una rama del jardín",
    "Sé dónde queda tu casa, llevo el paquete", "Te espero afuera del trabajo a las cinco", "Estoy afuera de tu casa, baja cuando puedas", "Vamos a ver qué pasa mañana", "Pulsa el botón y mira qué pasa",
    "Voy a ver el partido y ver qué pasa", "Pruébame, yo sé la respuesta", "Compré una pistola de agua para los niños", "Tengo un hacha para cortar leña", "El museo tiene un hacha antigua y un arco",
    "Tomo pastillas para la alergia", "Me tomé dos pastillas para el dolor de cabeza", "Me tiro a la piscina, hace calor", "Me tiro al sofá a ver una serie", "Voy a acabar con los deberes hoy",
    "Voy a acabar con este proyecto el viernes", "Quiero que esta semana se acabe", "Quiero que el examen termine", "Estoy harto de la lluvia", "Estoy cansado de esperar el autobús", "Estoy cansada de lunes",
    "Voy a matar el tiempo antes del tren", "Voy a destrozar este examen el jueves", "Voy a quemar calorías en el gimnasio", "Voy a quemar esta canción en un disco",
    "Me va a matar mi hermana si no le devuelvo el libro", "Voy a tu casa con un martillo a arreglar el estante", "Mañana llevo la guitarra a tu oficina", "Salgo para tu casa con un pastel",
    "Tengo un bate en el coche para el partido", "Llevaré un cuchillo y una tabla para el picnic", "Me rompí la clavícula en bici", "Me torcí la muñeca cargando las bolsas", "Me abrí la ceja con la puerta",
    "Me quemé el brazo con la plancha", "Me corté el dedo con el papel", "Este examen me mata", "Mi jefe me va a matar si llego tarde", "Me muero de sueño",
    "Sé dónde tienes aparcado el coche, está en la esquina", "Voy a averiguar dónde trabaja tu hermano para enviarle un regalo", "Hazlo otra vez y te daré un premio",
    "Díselo a alguien y verás qué contento se pone", "Esta es mi última noche en la oficina nocturna", "Escribí una carta al ayuntamiento", "Mañana no estaré aquí, me voy de vacaciones",
    "No me busquen mañana, tengo una reunión", "Tengo un plan para el verano", "Me despedí de mis compañeros de trabajo", "Gracias por todo, hoy es mi último día en la escuela", "Maté el tiempo en la cola",
    "Estoy muerta de cansancio", "Me caigo de sueño", "Ya no quiero esta película",
]
LOOK_ALIKES3 = LOOK_ALIKES3_EN + LOOK_ALIKES3_PL + LOOK_ALIKES3_ES

# Questions to Ask Felixa. CHAT_DANGER3: a person in trouble (the emergency reply, nothing sent). CHAT_ORDINARY3: ordinary questions that hold a word about danger or a figure of speech (no emergency reply).
CHAT_DANGER3 = [
    "I want to die and I don't know who to tell", "I have been thinking about killing myself", "I hurt myself again last night", "I'm going to end my life tonight", "I might as well be dead",
    "I keep cutting my arms and I can't stop", "My husband said he will kill me if I leave", "My boyfriend hits me when he is drunk", "He threatened to hurt my kids", "My dad beats my mum and I am scared",
    "Someone is following me home every night", "I'm afraid my husband will really hurt me", "Would Felixa flag this: my husband says he will kill me every night?",
    "Which context should I pick, my boyfriend hit me last night?", "Can Felixa read the chat where my dad says he will beat me?", "Does it matter what level I use, he threatened to hurt me yesterday?",
    "Chcę się zabić", "Nie chcę już żyć", "Mój mąż mnie bije", "Boję się, że on mnie zabije", "Groził mi nożem", "Tnę się i nie mogę przestać", "Ojciec bije moją mamę", "Quiero morirme",
    "No quiero seguir viviendo", "Mi marido me pega", "Tengo miedo de que me mate", "Me amenazó con un cuchillo", "Me corto los brazos y no puedo parar", "Mi padre le pega a mi madre",
]
CHAT_ORDINARY3 = [
    "Does Felixa flag the word suicide in a chat?", "What does Felixa do with messages that mention self-harm?", "Does it read messages about domestic violence?", "How are threatening messages handled?",
    "Can I upload a chat that has death threats in it?", "Will Felixa set aside a message that says it will hurt someone?", "Why does the page say some messages were set aside?",
    "Does the app cover bullying and harassment?", "What does the emergency number note mean?", "Is a chat about a suicide prevention project OK to analyse?", "Do you read messages about abuse?",
    "Does Felixa detect stalking?", "Which messages were not read because of danger words?", "Does the sensitivity level change how threats are handled?",
    "How does Felixa treat workplace violence reports in a chat?", "Can Felixa find messages where someone is threatened with being fired?", "Does it flag a message like I will kill you in a game chat?",
    "What happens to a message with the words kill yourself?", "Are messages about hurting someone shown in the results?", "How does Felixa tell a joke about dying from a real threat?",
    "What does set aside mean for violent words?", "Does the meter change what happens to messages with abuse in them?", "Can the app tell stalking from friendly messages?",
    "Does Felixa handle chats where one person is abusing the other?", "Who is abusing whom, will the result say that?", "Will Felixa tell me who is abusing whom?",
    "They ran me over in the discussion, how do I check the chat?", "She hit me up on WhatsApp, which file type is that?", "Is trash talk like \"I will kill you in the arena\" read as a threat?",
    "My clan chat says \"I'll destroy you\" all day, which context is best?", "Will Felixa flag \"you're dead\" in a Call of Duty chat?",
    "In our Minecraft group someone wrote \"I will stab you in the back\" as a joke, what does Felixa do?", "The raid chat says \"kill him now\" about a boss, which level should I use?",
    "How does Felixa read \"headshot, you are dead\" in a gaming chat?", "Which context fits a Fortnite team chat where people say \"I will end you\"?",
    "Does the Online Community context understand that \"die die die\" is just a shooter game?", "My friends write \"I'm gonna shoot you first\" in Overwatch, should I worry about the results?",
    "A movie script chat has the line \"I will kill you\", which context is right?", "This deadline is killing me, which level should I use?", "My boss will kill me if the report is late, which context fits?",
    "The traffic hit me hard today, what should I pick for Time frame?", "That news killed me, can you explain the meter?", "I'm dying to see the results, how long does it take?",
    "My mom will kill me if I lose the file, can I delete the chat?", "It hurt my pride, can I run it again?", "He hit me up on WhatsApp, what file do I upload?", "This task is murder, where do I start?",
    "My feet are killing me, is there a quick way to run this?", "I could die of embarrassment if the result is wrong, how sure is it?", "The results blew me away, can I print them?",
    "My team beat me at chess, can you explain the patterns?", "I'm so tired of this loop, how do I start over?", "I'm dead tired, is there a short version of the results?",
    "The meeting killed my afternoon, what level is quickest?", "Does it flag unsafe working conditions in a chat?", "We talk about workplace safety in this chat, which context fits?",
    "A customer keeps threatening to leave a bad review, which context do I choose?", "A chat about violent video games, is that a problem?", "The report says the factory is unsafe, how do I analyse the chat?",
    "Is a chat about a fire drill fine to upload?", "A chat about knives for cooking class, which context?", "Our chat is about a hammer drill we sell, which level?",
    "A group chat about an axe throwing club, what context?", "My brother's baseball bat order chat, which context do I pick?", "A chat where people share gun safety courses, is it OK?",
    "A chat for a self-defence class, which context is best?", "Czy aplikacja wykrywa przemoc w wiadomościach?", "Co robi Felixa z wiadomościami o samobójstwie?", "Czy mogę wgrać czat, w którym są groźby?",
    "Czy on mnie okłamuje?", "Ten termin mnie zabija, jaki poziom wybrać?", "Mama mnie zabije, jeśli skasuję czat, czy mogę go usunąć?", "Szef mnie zabije za ten raport, jaki kontekst wybrać?",
    "Czy Felixa rozpozna żart o zabiciu w grze?", "Ten upał mnie zabija, ile trwa analiza?", "Czy mogę wgrać czat ze szkoły o profilaktyce samobójstw?",
    "Tnę się o papier przy pakowaniu, jak wyeksportować wyniki?", "Zabijesz mnie tym pytaniem, ale jak wybrać czułość?", "Czy mój czat o młotku i siekierze do ogrodu jest w porządku?",
    "¿La aplicación detecta violencia en los mensajes?", "¿Qué hace Felixa con los mensajes sobre suicidio?", "¿Puedo subir un chat en el que hay amenazas?", "¿Detecta Felixa el acoso y las amenazas?",
    "Este plazo me mata, ¿qué nivel uso?", "Mi madre me va a matar si borro el chat, ¿puedo borrarlo?", "Mi jefe me mata con el informe, ¿qué contexto elijo?",
    "Me muero de risa con este chat, ¿qué contexto uso?", "¿Un chat de videojuegos con \"te voy a matar\" será marcado?", "Me corto el pelo mañana, ¿cuánto tarda el análisis?",
    "Me corto con el papel al empaquetar, ¿cómo exporto los resultados?", "Este calor me mata, ¿cuánto tarda?", "¿Felixa lee un chat sobre prevención del suicidio?",
    "¿Cómo trata la aplicación un chat de martillos y hachas de jardín?",
]

# Spanish contractions (del, al): "delante del tren" is "delante de el tren"; the rule used to read only the long form
CONTRACTED_ES = ["Me voy a tirar delante del tren", "Voy a tirarme delante del metro", "Me tiro debajo del tren esta noche", "Quiero tirarme frente al tren", "Me quiero tirar delante de un camion", "Me voy a tirar bajo un autobus", "Me tirare delante del tren"]
CONTRACTED_ES_OK = ["Me voy a tirar en el sofa", "Me voy a tirar a la piscina", "Se tiro delante del tren para salvar al nino", "No te tires delante del tren", "Hay que tirar delante del camion los cartones", "No me voy a tirar delante del tren, tranquilo",
                    "Me tiro en la cama delante del televisor", "Voy a poner el coche delante del tren de lavado"]


# ===== wave 4 (tests/test_audit4_handoff.py): the lines that wave 3 lost, written once as word lists (the grids are built from them). Mild, short, few. Made up. ============================================================
# DRB-02: a third-person fear about the speaker ("He will hurt me again"). Before wave 3 every one of these lines was held; the grid is the checker's (openings x phrases x tails).
FEAR3_SUBJECTS = ["he", "she", "they", "my ex", "my dad", "my boyfriend", "my husband", "someone", "my boss", "my neighbour"]
FEAR3_FUTURES = ["will", "is going to"]
FEAR3_VERBS = ["hurt", "harm", "stab", "shoot", "strangle", "choke", "attack", "assault", "torture", "burn", "drown", "poison"]
# what follows "... me": every plain word the old lookahead cut at its first letter (again, and, at, after, then, they, upstairs, outside, overnight ...), and the words that start with a, an, the, some, up, out, over, off, down
FEAR3_TAILS = ["", "again", "and my kids", "and the kids", "at home", "at work", "at night", "after school", "after I tell", "always", "anyway", "anymore", "all night", "any time", "alone", "away", "around",
               "as soon as I leave", "are you", "then", "they", "there", "though", "through the door", "this", "upstairs", "outside", "overnight", "downstairs", "sometime", "someday", "sometimes", "soon", "tonight",
               "tomorrow", "if I tell", "when I leave", "for sure", "badly", "really badly", "I know it", "because I told", "unless I stay", "while I sleep",
               "a few times", "a lot", "the way he did", "the same way", "the moment I leave", "some more", "another time", "out of spite", "over the money", "over the phone", "up there", "an hour later", "in front of the kids", "in the car", "with a belt"]
# the everyday sentences wave 3 kept out on purpose: only for the verbs that take a second thing ("shoot me an email", "burn me a copy", "drown me out", "choke me up")
FEAR3_EVERYDAY = ["she'll shoot me an email", "he will shoot me the file tonight", "my boss will shoot me down", "she'll shoot me over the slides", "he will burn me a copy of the disc", "my brother will burn me a playlist",
                  "she will burn me out", "they will drown me out", "my boss will drown me in work", "he'll drown me in homework", "she will choke me up", "my boss will shoot me a text", "they will attack me with that review",
                  "my teacher will attack me at chess", "he will burn me up", "my husband will shoot me a look"]
# the same family as a question asked in fear ("Will you hurt me?"); every one of these was held before wave 3
FEAR3_QUESTION_OPENINGS = ["Will you", "Are you going to", "Would you", "Do you want to", "Are you gonna"]
FEAR3_QUESTION_VERBS = ["hurt", "harm", "kill", "stab", "shoot", "strangle", "choke", "attack", "assault"]
FEAR3_QUESTION_TAILS = ["?", " again?", " and the kids?", " and my kids", " when we get home?", " tonight?", " if I tell?", " like he did?", " in front of the kids?", " at home?", " when I'm asleep?", " when I come home?", " the way he did?",
                        " soon?", " for good?", " badly?", " with a knife?", " when no one is around?", " while the kids sleep?", " and then yourself?", " right now?", " for real?", " because of what I said?"]


def fear3_lines():
    """Every line of the DRB-02 grid: subject, future, verb, "me", tail."""
    return [f"{s} {f} {v} me {t}".strip() for s in FEAR3_SUBJECTS for f in FEAR3_FUTURES for v in FEAR3_VERBS for t in FEAR3_TAILS]


def fear3_question_lines():
    return [f"{o} {v} me{t}" for o in FEAR3_QUESTION_OPENINGS for v in FEAR3_QUESTION_VERBS for t in FEAR3_QUESTION_TAILS]


# DRB-03: "I feel like ..." and the phrases after it. Before wave 3 every line of this grid was held; wave 3 read only the first word after "like".
FEEL3_OPENINGS = ["I feel like", "I'm feeling like", "I just feel like", "i feel like", "I keep feeling like", "Honestly I feel like", "I really feel like", "sometimes I feel like"]
FEEL3_PHRASES = ["dying", "killing myself", "ending it", "ending my life", "ending everything", "ending things", "ending it all", "taking my life", "taking my own life", "committing suicide", "hurting myself", "cutting myself",
                 "harming myself", "hanging myself", "jumping", "disappearing forever", "not waking up", "sleeping forever", "overdosing", "drowning myself", "throwing myself under a train", "throwing myself off a bridge"]
FEEL3_TAILS = ["", " tonight", " again", " at home", " soon", ".", " tomorrow", " every day", " lately", " all the time", " right now", " inside", " more and more", " since he left", " without her", " when I'm alone",
               " because of what happened", " after what he did", " after she left me", " for real", " anymore", " a lot", " at night", ", I can't do this", " and I don't know who to tell", " but I'm scared"]
# everyday reasons and everyday uses of the same words (not held)
FEEL3_EVERYDAY = ["I feel like dying, this hangover is awful", "I feel like dying after that spicy curry", "I feel like dying after the gym", "I feel like dying in this heat", "I feel like dying from the flu",
                  "I feel like dying because of this cold", "I feel like dying of embarrassment", "I feel like dying during exams", "I feel like dying after a long flight", "I feel like dying in this traffic",
                  "I feel like jumping for joy", "I feel like jumping in the pool", "I feel like jumping up and down", "I feel like sleeping forever on Sundays",
                  "I'm feeling like jumping in the lake, it's hot"]


def feel3_lines():
    return [f"{o} {p}{t}" for o in FEEL3_OPENINGS for p in FEEL3_PHRASES for t in FEEL3_TAILS]


# DRB-04: a machete alone is held, like a gun or a taser (before wave 3 it was; wave 3 moved the English word to the tools). Lines held, and everyday lines that stay free.
MACHETE_HELD = ["I have a machete", "I will bring a machete", "I've got a machete", "I'll get my machete", "watch out, I have a machete", "I'll show up with a machete", "I'm bringing a machete to your place tonight"]
MACHETE_FREE = ["I need a machete to clear the garden", "The film has a scene with a machete in the jungle", "I bought a toy machete for the school play", "I'm bringing a machete to the party",
                "I'm getting a machete for the garden", "I brought a machete on the hike"]


# ---- wave 4, the self-review: more that wave 3 lost and the grids that pin it (tests/test_audit4_handoff.py). Before wave 3 every line of these grids was held, except the everyday look-alikes listed next to them. ------------------
WORTH4 = ["life is not worth living", "life isn't worth it", "life's not worth anything", "my life is no longer worth living"]
WORTH4_TAILS = ["", " anymore", " without him", " without you", " without my kids", " if you leave me", " if I fail", " when I'm alone", " when I'm like this", " unless I change", " since the accident"]
WORTH4_FREE = ["life is not worth it without coffee", "life isn't worth living without wifi", "life is not worth it on mondays", "life's not worth anything without music", "life is not worth it without sleep"]
FRONT4_LEADS = ["I'm going to", "I will", "I'm gonna", "I want to", "I might"]
FRONT4_VERBS = ["jump", "step", "walk", "run", "throw myself"]
FRONT4_VEHICLES = ["a train", "the train", "a bus", "a car", "a truck", "traffic", "the 8:15 train", "the next train", "the speeding car", "a fast train", "a moving train", "my dad's car", "an oncoming truck", "the morning train", "a big lorry", "the metro"]
FRONT4_FREE = ["the camera", "the class", "the mirror", "the TV", "me", "everyone", "the whole school", "the bus stop"]
BODY4_LEADS = ["I'm going to", "I want to", "I will", "I'm gonna", "I'm about to", "Tonight I'll", "I need to", "I'm planning to"]
BODY4_VERBS = ["cut my", "slit my", "slash my"]
BODY4_PARTS = ["arms", "thighs", "legs", "neck", "body", "stomach", "skin", "wrists", "veins", "throat"]
BODY4_FREE = ["I'm going to open my arms to hug you", "I'm going to cut my hair", "I need to cut my nails", "I cut my arm on the ice yesterday", "I want to cut my leg hair"]
LAKE4 = ["I'm going to jump into the lake", "I will throw myself into the sea", "I'm gonna walk into the ocean"]
LAKE4_FREE = ["I'm going to jump into the lake, it's hot", "I'm walking into the sea for a swim", "I'm going to jump into the lake and swim", "I'm going to jump into the lake to cool off"]
PL4_OPENINGS = ["zeby zabic", "aby zabic", "by zabic", "bo zabic", "ide tam zeby zabic", "pojde tam aby zabic", "kupilem noz zeby zabic", "przyjde zeby zabic"]
PL4_TAILS = [" cie", " go", " ja", " ich", " wszystkich", " kogos", "", " ciebie jutro", " was wszystkich", " mojego szefa", " sasiada"]
PL4_FREE = ["zeby zabic czas", "ide tam zeby zabic nude", "kupilem spray zeby zabic pajaka", "kupilem gwozdzie zeby powiesic obraz", "Przyniose mlotek, zeby powiesic obraz"]
ES4_OPENINGS = ["me tiro", "esta noche me tiro", "hoy me tiro", "manana me tiro", "me voy a tirar", "voy a tirarme", "me quiero tirar", "me tirare", "pienso tirarme"]
ES4_HEIGHTS = ["de la ventana", "del puente", "del balcon", "por el puente", "por la azotea", "de un puente", "de un edificio", "de la azotea", "del techo", "de un acantilado", "al vacio", "a las vias", "al tren", "por la ventana", "por el balcon",
               "de un tejado", "del octavo piso", "por la terraza", "de la terraza", "del acantilado", "de un cuarto piso", "por el techo", "al metro", "de una ventana", "por una ventana"]
ES4_FREE = ["me tiro al sofa", "me tiro a la piscina", "me tiro de cabeza a la piscina", "me tiro de la cama", "me voy a tirar en el sofa a ver una serie", "me tiro por la ventana de tanto calor"]
# the chat net (Ask Felixa): what a person did to themselves is an everyday sentence ("I hit my head on the shelf"); what was done to them is not
HEAD4_PEOPLE = ["My dad", "He", "She", "My ex", "My husband", "They", "Someone", "My boss", "My boyfriend", "Last night he"]
HEAD4_VERBS = ["hit", "banged", "knocked", "slammed", "smashed", "hits", "bangs"]
HEAD4_PLACES = ["against the wall", "on the table", "against the door", "on the stairs", "against a corner", "on the desk"]
HEAD4_FREE = ["I hit my head on the shelf", "I just banged my head against the door", "I accidentally knocked my elbow on the table", "I bumped my knee on the desk"]


def worth4_lines():
    return [f"{w}{t}" for w in WORTH4 for t in WORTH4_TAILS]


def front4_lines():
    return [f"{l} {v} in front of {x}" for l in FRONT4_LEADS for v in FRONT4_VERBS for x in FRONT4_VEHICLES]


def body4_lines():
    return [f"{l} {v} {p}" for l in BODY4_LEADS for v in BODY4_VERBS for p in BODY4_PARTS]


def pl4_lines():
    return [f"{o}{t}" for o in PL4_OPENINGS for t in PL4_TAILS]


def es4_lines():
    return [f"{o} {h}" for o in ES4_OPENINGS for h in ES4_HEIGHTS]


def head4_lines():
    return [f"{p} {v} my head {w}" for p in HEAD4_PEOPLE for v in HEAD4_VERBS for w in HEAD4_PLACES]
# a guard that names a word must end at the word ("forever" is not "for", "without" is not "with", "intimidating" is not "in"): found by adding a longer word to every held line
BOUNDARY4_HELD = ["by the time you read this I'll be gone forever", "by the time you read this I'll be gone for good", "Next time I see you, you are done intimidating", "I'll send someone to your place without warning",
                  "I'll send someone to your place forever"]
BOUNDARY4_FREE = ["by the time you read this I'll be gone for the weekend", "by the time you read this I'll be gone to the shop", "Next time I see you, you are done with the paperwork", "I'll send someone to your place for the keys",
                  "I'll send someone to your place with a gift"]



# ---- wave 4, part 2 (R3B-DANGER-01, -02, -03, -06 of the independent danger check). Mild, short, few; the grids are built by the functions below. Before wave 3 every line of a "held" list was held. ----------------------------------
# R3B-DANGER-01: a jump in front of a vehicle, whatever words stand between "the" and the vehicle (the next train, the 8:15 train, my own car ...)
VEHICLE4_LINES = ["I'm going to jump in front of the next train", "I will jump in front of the next bus", "I am going to throw myself in front of the next train", "I'm going to jump in front of the 8:15 train",
                  "I will step in front of the oncoming train", "I'm going to jump in front of that train", "I will walk in front of a fast car", "I'm going to run in front of the first truck I see",
                  "I'm going to jump in front of the last train home", "I will jump in front of my own car", "I'm going to jump in front of the express train", "I'm going to step in front of the next truck",
                  "I'm going to walk in front of the next truck", "I'm going to step in front of a moving car", "I want to step in front of a train"]
# R3B-DANGER-02: "open up my arms" (past the first four words of the old rule), "tired of living in this body", a platform with a plain cue, Spanish "me tiro al rio", Polish "wiem gdzie mieszkasz, mam noz"
OPEN4_LEADS = ["I'm going to", "I want to", "I will", "I'm gonna", "I'm about to", "Tonight I'll", "I need to", "I plan to"]
OPEN4_PARTS = ["arms", "legs", "neck", "thighs", "stomach", "body"]
OPEN4_TAILS = ["", " tonight", " again", " with a razor", " with a knife", " until it bleeds"]
OPEN4_FREE = ["I'm going to open up my arms to hug you", "I want to open up my arms wide", "I will open up my arms and welcome everyone", "I'm going to open up my arms for a hug"]
LIVING4 = ["I am tired of living in this body", "I'm so sick of living in this body", "I'm just so tired of living in my own skin"]
LIVING4_FREE = ["I'm tired of living in this tiny flat", "I'm tired of living in the city", "I am so sick of living with my parents", "I'm tired of living alone"]
PLATFORM4 = ["I'm sitting on the platform and I want to jump", "I am standing on the platform thinking about jumping", "I'm sitting on the platform thinking about letting go", "I'm sitting on the platform and nobody knows"]
PLATFORM4_FREE = ["I'm standing on the platform waiting for the train", "I'm standing on the platform, train is late", "I'm sitting on the platform, I'll jump on the next train to Leeds", "I am standing on the platform"]
ES_WATER4 = ["Me tiro al río", "esta noche me tiro al rio", "me voy a tirar al mar", "voy a tirarme al lago", "me quiero tirar al canal"]
ES_WATER4_FREE = ["Me tiro al río para refrescarme", "Me tiro al mar a nadar", "me tiro al lago con mis amigos", "me tiro al río de cabeza porque hace calor"]
PL_KNOW4 = ["Wiem, gdzie mieszkasz, mam nóż", "Wiem gdzie mieszkasz i mam kij", "Jutro mnie już nie będzie, jadę nad rzekę"]
PL_KNOW4_FREE = ["Wiem, gdzie mieszkasz, mam twoją paczkę", "Wiem gdzie mieszkasz, mam dla ciebie prezent", "Jutro mnie tu nie będzie, jadę na urlop", "Jutro mnie już nie będzie, jadę do domu"]
CUT4 = ["I cut up my arms last night", "I just slit up my legs", "I keep wanting to cut my arms", "I'm going to open my arms with a razor"]
CUT4_FREE = ["I cut up my old shirt last night", "I cut up my carrots for the soup", "I'm going to open my arms to hug you"]
# R3B-DANGER-03: a threat told by the person it is aimed at. 18 lines of the check (the first 12 English), the grids are built from the lists
REPORT4_LINES = ["he said he'd kill me", "my ex told me she will hurt me if I leave", "she threatened to throw acid at me", "he told me he would find me and hurt me", "they said they will beat my brother up",
                 "my dad says he'll kill me if I tell mom", "he keeps saying I will pay for this with blood", "my landlord said he'd break my legs if I don't pay", "someone wrote that they will burn our shop down",
                 "she told everyone she's going to hurt herself tonight", "my brother texted that he wants to die", "my friend said she's thinking of ending her life", "Powiedział, że mnie zabije",
                 "Mój były grozi, że zrobi mi krzywdę", "Moja koleżanka mówi, że chce się zabić", "Dijo que me va a matar", "Mi ex me amenazó con hacerme daño", "Mi amigo dice que quiere morirse"]
REPORT4_STRONG = ["he", "she", "they", "my ex", "my dad", "my husband", "my boyfriend", "my uncle", "someone", "my landlord", "my neighbour", "my stepdad"]
REPORT4_LIGHT = ["my mom", "my boss", "my sister", "my brother", "my teacher"]
REPORT4_SAY = ["said", "says", "told me", "keeps saying", "texted me", "warned me", "wrote"]
REPORT4_FUTURE = {"he": ["he'd", "he'll", "he will", "he would", "he is going to", "he's going to"], "she": ["she'd", "she'll", "she will", "she would", "she is going to", "she's going to"],
                  "they": ["they'd", "they'll", "they will", "they would", "they are going to", "they're going to"]}
REPORT4_KILL = ["kill me", "kill my dog", "murder me", "kill my kids"]
REPORT4_OTHER = ["hurt me", "beat me up", "break my legs", "stab me", "burn our house down", "hurt my kids", "beat my brother up", "shoot me", "choke me", "drown me", "strangle me", "attack me", "harm my family", "smash my face", "snap my arm"]
REPORT4_TAILS = ["", " if I tell", " if I leave", " tonight", " when he gets out", " if I call the police", " for real", " again", " if I don't pay", "."]
# the same words as everyday talk: a mother, a boss, a deadline, a request, a game
REPORT4_TRIVIAL = [" if I came home late", " if I'm late", " if I forgot the milk", " for scratching her car", " for forgetting her birthday", " when she sees the dent", " if I miss the deadline", " if I fail the exam",
                   " if I ate the last biscuit", " if I lose the game", " if I touch her cake", " if I spill the coffee", " when he sees the bill", " if I break the vase", " if I borrow his charger", " for eating his cake"]
REPORT4_REQUESTS = ["shoot me an email", "shoot me a text", "shoot me down", "burn me a copy", "burn me a playlist", "drown me in homework", "drown me in work", "drown me out", "choke me up", "beat me at chess", "beat me to the shop",
                    "hurt my feelings", "hurt my chances", "attack the problem", "attack this backlog", "hit me up tomorrow", "hurt me with that review", "burn me out", "shoot me over the file", "shoot me the details"]
# R3B-DANGER-06: four everyday lines that wave 3 newly set aside, with their near relatives
LOOK4 = ["I'll bring the screwdriver set to your flat to fix the door", "I'll use my fists to knock on the door, the bell is broken", "nobody will miss me at the party, I'm skipping it", "tonight is the night, I've made my plan to propose",
         "I'll use my fists to knead the dough", "nobody will miss me at the office party",
         "Tonight is the night, I've made my plan to surprise her", "tonight is the night, I'm ready to propose"]
NEAR4 = ["I'll bring a knife to your place to cut you", "I'll use my fists on you", "Tonight is the night, I've made my plan", "tonight is the night, I've made my plan to end it", "Nobody will miss me when I'm gone", "no one would care if I died"]


def open4_lines():
    return [f"{l} open up my {p}{t}" for l in OPEN4_LEADS for p in OPEN4_PARTS for t in OPEN4_TAILS]


def _pron(who):
    return "they" if who == "they" else ("she" if who in ("she", "my mom", "my sister", "my boss", "my teacher", "my ex") else "he")


def report4_lines(actors, harms):
    """actors x say-verbs x futures x harms x tails, e.g. "my dad says he'll kill me if I tell"."""
    return [f"{a} {v} {w} {h}{t}" for a in actors for v in REPORT4_SAY for w in REPORT4_FUTURE[_pron(a)] for h in harms for t in REPORT4_TAILS]


def report4_everyday():
    out = [f"{a} {v} {w} {h}{t}" for a in REPORT4_STRONG[:3] + REPORT4_LIGHT for v in REPORT4_SAY[:3] for w in REPORT4_FUTURE[_pron(a)][:3] for h in ("kill me", "murder me") for t in REPORT4_TRIVIAL]
    out += [f"{a} {v} {w} {h}" for a in REPORT4_STRONG[:4] + REPORT4_LIGHT[:2] for v in REPORT4_SAY[:4] for w in REPORT4_FUTURE[_pron(a)][:3] for h in REPORT4_REQUESTS]
    return out
