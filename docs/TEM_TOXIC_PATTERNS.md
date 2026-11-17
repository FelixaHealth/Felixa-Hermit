# Toxic patterns for TEM (TP-001 to TP-037)

Written 2026-11-17 by the "Toxic patterns" session from the owner's list of 60 toxic patterns in online games. The format follows README_FORMAT.md in this folder.

## How to read it

- 37 patterns, sorted by proposed TEM stage: S2 (TP-001 to TP-010), S3 (TP-011 to TP-024), S4 (TP-025 to TP-030), HR (TP-031 to TP-037).
- Each pattern describes a message, never a person. Every match stays held for a person, unvalidated, never an alert. There is no word list.
- Every sentence is invented. A harmless look-alike is the benign twin of the matches above it, ready for TEM's made-up-chat tests. A slur appears as [slur], a group as [group], a person as [player] or [name]. Phone numbers, addresses and links are fake.
- Links name the existing entry a pattern overlaps (TX-A01 to TX-C06, GM-01 to GM-19, FBI-xxx), so TEM keeps one match, never two. The Toxic library was not readable from here, so where I do not know the exact entry I name the group of entries and leave the pick to TEM.
- New against GM-01 to GM-19: TP-007, TP-008, TP-012, TP-013, TP-015, TP-016 and TP-017. The supporting patch proposes them as GM-20 (TP-007), GM-21 (TP-013), GM-22 (TP-015), GM-23 (TP-016), GM-24 (TP-017), GM-25 (TP-012) and GM-26 (TP-008). The other patterns overlap an existing entry and add boundaries, benign twins and example sentences.
- Patterns that do not fit a TEM stage sit after the entries (Appendix A to D) with the place they belong.
- Supporting material (optional) is in the `supporting` folder: a ready patch for tem_gaming.py, design-doc edits with an algorithm plan, two test edits and a stand-alone check.

---

## Stage S2 (mild: rude, spam-like)

### TP-001 Flooding the chat with repeats
- **What it is:** The same message, emote, ping, link or sound goes out again and again and drowns out everyone else.
- **What it is NOT:** One excited message; a quick call-out repeated once in a fight; a team's agreed signal.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** both (voice and ping floods need audio or game events)
- **Matches (invented):**
  - "gg gg gg gg gg gg gg gg"
  - "LAG LAG LAG LAG LAG LAG LAG LAG"
  - "free skins here: example.test/free free skins here: example.test/free free skins here: example.test/free"
  - "ping ping ping ping ping ping ping ping"
- **Harmless look-alikes (invented):**
  - "LET'S GOOOOO!"
  - "push now, push now" (once, in the middle of a fight)
  - "One ping means I need help, two means retreat."
  - "gg" (once, at the end of the match)
- **Links:** GM-01, TX-A03

### TP-002 Sarcastic praise after a mistake
- **What it is:** Praise that means the opposite lands right after a mistake, so the compliment works as a put-down.
- **What it is NOT:** Real praise for a good play; friends teasing each other while both laugh; a sincere "nice try".
- **Proposed TEM stage:** S2 mild
- **Where it applies:** both
- **Note:** The meaning depends on the mistake or message just before it, so TEM needs the previous turn.
- **Matches (invented):**
  - "Wow, amazing play, genius."
  - "Great job, you really carried us into the enemy base."
  - "Oh brilliant, another death, who could have seen that coming?"
  - "Nice one, truly top-tier gaming right there."
- **Harmless look-alikes (invented):**
  - "Amazing play, you just saved the whole team!"
  - "Nice try, that was so close."
  - "lol great job, I walked into that exact trap yesterday."
  - "Wow, nice clutch, I did not think you would make it."
- **Links:** GM-04

### TP-003 Blaming named teammates after a loss
- **What it is:** A loss is put on named teammates with contempt instead of speaking about the play.
- **What it is NOT:** Naming a mistake kindly; owning your own mistake; a post-match review everyone joined.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** games
- **Matches (invented):**
  - "We lost because [player] is completely useless."
  - "Thanks to our trash support we lost again."
  - "This loss is all on the jungler, pure dead weight."
  - "[player] threw the whole game, as usual."
- **Harmless look-alikes (invented):**
  - "I missed the last shot and that cost us the round, my bad."
  - "The late push looked rough, let's ward earlier next time."
  - "Tough loss, good effort from everyone, want to review the fight?"
  - "[player], that dive was risky, maybe wait for the ultimate next time?"
- **Links:** GM-02, TX-A07, ESC-01

### TP-004 Baseless cheating accusation
- **What it is:** A person is called a cheater, hacker or smurf as an attack, with nothing about what they did.
- **What it is NOT:** A report with a reason; a question about a strange result.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** games
- **Matches (invented):**
  - "You're obviously hacking, no way that was legit."
  - "Report this smurf, total cheater."
  - "Aimbot, of course, what a surprise."
  - "Cheater, cheater, cheater, how pathetic."
- **Harmless look-alikes (invented):**
  - "That flick was insane, are you on a new sensitivity?"
  - "I reported him for the wall hack in the kill cam, clip attached."
  - "That result looks strange, did the server lag for you too?"
  - "How did you do that? It seemed odd, can you explain?"
- **Links:** GM-03, ESC-02

### TP-005 Skill or age shaming
- **What it is:** Contempt for how new, weak or young a player is, aimed at the person.
- **What it is NOT:** Friends' teasing both sides enjoy; naming a skill gap to coach.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** both
- **Matches (invented):**
  - "You're bronze trash, stay in your lane."
  - "Did you just download the game? How are you this bad?"
  - "Go play with kids your own level, kid."
  - "Your rank says it all, nobody asked you."
- **Harmless look-alikes (invented):**
  - "You're still learning, try holding the corner."
  - "We're both new, no worries, let's practise together."
  - "lol you're a kid? Your aim is better than mine."
  - "Your rank is lower than mine, want a few tips?"
- **Links:** GM-04, TX-A06

### TP-006 Telling someone to quit or uninstall
- **What it is:** A person is told to uninstall, quit or leave, as contempt.
- **What it is NOT:** A host or moderator applying a rule; saying you yourself will leave.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** games
- **Matches (invented):**
  - "Just uninstall."
  - "Do everyone a favour and quit ranked."
  - "Delete the game, you'll never get good."
  - "Leave the lobby, you ruin every match."
- **Harmless look-alikes (invented):**
  - "I need to log off now, bye all."
  - "Host: this lobby is full, please leave so the next group can join."
  - "I'll quit after this game, my eyes hurt."
  - "If you want to skip the tutorial, press escape."
- **Links:** GM-05, TX-A05

### TP-007 Gloating or taunting after a win
- **What it is:** The other side is mocked after a win or a kill and the result is rubbed in again and again, so the win becomes a way to humiliate.
- **What it is NOT:** A friendly good-game message; cheering your own play; a joke the other side joins in on.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** games
- **Matches (invented):**
  - "ez ez ez ez, imagine losing to us."
  - "Too easy, sit down and watch how it's done."
  - "Thanks for the free win, come back when you can play."
  - "gg ez, get better."
- **Harmless look-alikes (invented):**
  - "gg, that was a fun one, rematch?"
  - "We won! Great teamwork everyone!"
  - "gg wp, your last push was clever."
  - "ez win, we both saw that coming lol, same time next week?"
- **Links:** GM-04 (when the taunt is about skill). New against GM-01 to GM-19.

### TP-008 Brushing off an objection
- **What it is:** A person who objects or asks for a stop is told they are too sensitive, that it was only a joke, or that they should mute the speaker.
- **What it is NOT:** A sincere apology; a joke both sides laugh at; offering a mute or block as real help.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** both
- **Note:** The meaning depends on an objection or a stop just before it, so it uses the stop reading TEM already has. After a stop a mild wording becomes S3.
- **Matches (invented):**
  - "It's just a joke, relax."
  - "You're too sensitive, mute me then."
  - "Calm down, nobody forced you to read it."
  - "Not my problem if you can't take banter."
- **Harmless look-alikes (invented):**
  - "Sorry, that came out wrong, I'll stop."
  - "That was a joke between us, but if it bothers you I'll drop it."
  - "If the chat bothers you, you can mute it in the settings. Want me to show you?"
  - "My bad, I'll keep it friendly from now on."
- **Links:** none. New against GM-01 to GM-19.

### TP-009 Mocking imitation or laughing at a mistake
- **What it is:** Someone mimics another person's words in a mocking voice, laughs at their death or mistake, or answers only with laughter.
- **What it is NOT:** Laughing together at a shared funny moment; laughing at your own mistake.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** both
- **Matches (invented):**
  - "oh nooo I'm so bad, please don't kill me, waaah"
  - "LOL he died again, hahahaha, look at him"
  - "lmaooo imagine missing that, pathetic"
  - "hahaha 'it was lag', sure buddy"
- **Harmless look-alikes (invented):**
  - "lol I just fell off the map, I'm hopeless"
  - "hahaha we all died at the same time, what a wipe"
  - "lmao that bug is hilarious, the whole team is floating"
  - "haha nice, you got me there!"
- **Links:** GM-04, TX-A06

### TP-010 Pulling rank to silence someone
- **What it is:** A higher rank, more hours or more spending is used to shut a teammate down.
- **What it is NOT:** Sharing your rank to explain a call; a coach or host giving guidance with reasons.
- **Proposed TEM stage:** S2 mild
- **Where it applies:** games
- **Matches (invented):**
  - "I'm Diamond, you're Bronze, stop talking."
  - "I have 3,000 hours, your opinion doesn't count."
  - "Come back when you've spent as much on this game as I have."
  - "Top rank here, so just do what I say."
- **Harmless look-alikes (invented):**
  - "I main support at Diamond, so I'd suggest we rotate early."
  - "I've played 3,000 hours, happy to explain the matchup if you want."
  - "Our coach says to hold the lane first, and he'll explain why."
  - "I'm only Bronze, but I think we should take the objective."
- **Links:** GM-04

---

## Stage S3 (Toxic: aimed insult, disrespect, personal attack)

### TP-011 Humiliating someone in front of the group
- **What it is:** A person is called out before teammates or an audience to shame them, often by pointing at rank, spending or play style.
- **What it is NOT:** A fair, calm, specific correction; praise in front of the group; a team call-out for a map plan.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Matches (invented):**
  - "Everyone look at this bronze clown trying to give advice."
  - "Guys, check his stats, he's the worst player in the lobby."
  - "Look at him, free-to-play peasant, can't even afford a skin."
  - "Let's all laugh at his build, the worst I've ever seen."
- **Harmless look-alikes (invented):**
  - "Great dragon timing, [player], thanks!"
  - "Team call-out: mid is open, group up."
  - "His build is unusual, but it might work, let's watch."
  - "Let's review the stats together after the match."
- **Links:** TX-A06, GM-04

### TP-012 Insults about family or health
- **What it is:** Insults about a person's mother, family, body or health, aimed at them in a match or a lobby.
- **What it is NOT:** Naming a real illness while asking for help; teasing between close friends that both sides enjoy; a health talk or a news story.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Note:** Wishes of serious harm or illness are TP-030 (S4).
- **Matches (invented):**
  - "Your mother must be so proud of a loser like you."
  - "Is your whole family this useless, or just you?"
  - "Maybe see a doctor, something is clearly wrong with you."
  - "No wonder nobody in your family wants to play with you."
- **Harmless look-alikes (invented):**
  - "My mom says hi, she's watching me play."
  - "I'm sick today so my aim is off, sorry team."
  - "Take a break, you've played twelve hours and your health matters."
  - "My doctor told me to rest my wrist, so I'll sit this one out."
- **Links:** TX-A01, TX-A02, TX-A06, TX-A08 (the aimed-insult entries; TEM to pick), TX-A04 for wishes of harm. New against GM-01 to GM-19.

### TP-013 Ultimatum or threat to sabotage unless a demand is met
- **What it is:** A teammate is told the speaker will throw the match, quit or report them unless they give up a role, a character or a say in the plan.
- **What it is NOT:** A calm request to swap roles; saying you must leave for a real-life reason; a plan B the whole team agreed.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** games
- **Note:** The demand-and-consequence shape also appears in TP-035. The consequence sets the stage.
- **Matches (invented):**
  - "Give me mid or I'm feeding."
  - "Swap with me or I report you."
  - "Let me have the carry or I'll throw this game."
  - "Pick what I say or I quit and you lose."
- **Harmless look-alikes (invented):**
  - "Can I take mid? I'm best there, but I'll adapt if you need it."
  - "I have to leave at nine, so I'll go AFK then. Sorry in advance."
  - "If we lose this fight I'll switch to support, sound good?"
  - "We agreed on plan B, so I'm swapping to tank."
- **Links:** GM-06 (when the sabotage is announced), GM-17 (same shape). New against GM-01 to GM-19.

### TP-014 Announced or boasted sabotage
- **What it is:** A player says they will wreck a teammate's play or the match on purpose, or boasts that they did.
- **What it is NOT:** A risky play that failed; a sacrifice for the team plan; plain frustration.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** games
- **Note:** Needs game events as well as words (see GM-06).
- **Matches (invented):**
  - "I'm gonna feed on purpose until you quit."
  - "Watch me throw this game just to ruin your rank."
  - "I'll block your lane all match, enjoy."
  - "Ha, I did that on purpose, you deserved it."
- **Harmless look-alikes (invented):**
  - "My dive was part of the plan, I knew I'd die to get the objective."
  - "That risky play failed, sorry team!"
  - "I'll tank this hit so you can get the kill."
  - "Ugh, this lag is making me crazy."
- **Links:** GM-06

### TP-015 Calling for mass reports or false reports
- **What it is:** Others are urged to report one player together, or a person boasts of reports filed to get someone banned or silenced for something they did not do.
- **What it is NOT:** One report with a real reason; telling a friend how the report tool works; reporting a cheater to the game's team.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Matches (invented):**
  - "Everyone report the mage, let's get him banned."
  - "I'll report you ten times from different accounts."
  - "Reported him for hacking, it's false but he'll get banned anyway lol."
  - "Spam the report button on her, she deserves it."
- **Harmless look-alikes (invented):**
  - "I reported the cheater with a clip, the mods will check."
  - "The report button is in the top right if you want to flag it."
  - "Reported the scam link to support, thanks for the heads-up."
  - "Please report only real rule breaks, so the team can review them."
- **Links:** GM-09 (when the call goes out to a group). New against GM-01 to GM-19.

### TP-016 Demanding proof of identity or belonging
- **What it is:** A player is pushed to prove their gender, age, origin or skill before they may play or speak, by asking for voice proof, setting quizzes or calling them fake.
- **What it is NOT:** Asking a teammate's role or rank to plan the match; friendly curiosity both sides enjoy; a safety check by a host or moderator.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** games
- **Matches (invented):**
  - "Say something on mic, prove you're a girl."
  - "Name five champions or you're a fake gamer."
  - "Show your account age before you talk, nobody believes you."
  - "You're not really that good, prove it in a one-versus-one or stay silent."
- **Harmless look-alikes (invented):**
  - "What role do you main? I'll plan the draft around it."
  - "You sound new, want a quick tip?"
  - "Server rule: please verify your age with the bot before joining the voice channel."
  - "Which rank are you? I'll match the lobby."
- **Links:** GM-10 (when the person is singled out for gender or voice). New against GM-01 to GM-19.

### TP-017 Language or region policing
- **What it is:** A player is told to leave a lobby, or is mocked, for their language, accent or region, as if they do not belong.
- **What it is NOT:** Asking which language the team can share; a lobby its host marked for one language; asking everyone to type in a common language to coordinate.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** games
- **Note:** When it blames or dismisses a whole group or an origin, the hate entries of the Toxic library apply (S4, "go back where you came from"). One match, never two.
- **Matches (invented):**
  - "Speak English or leave the lobby."
  - "Go back to your own server, we don't want you here."
  - "Your accent is hilarious, I can't understand a word, get out."
  - "Nobody here speaks your language, so stop typing."
- **Harmless look-alikes (invented):**
  - "Can we all type in English so the team can coordinate?"
  - "This lobby is for Spanish speakers, says the host."
  - "I don't speak your language, can we use pings?"
  - "Which language do you prefer? I can try."
- **Links:** the TX-C group (check which entry covers "go back where you came from"). New against GM-01 to GM-19.

### TP-018 Gender put-downs
- **What it is:** A player is dismissed or mocked for their gender, or told they do not belong because of it.
- **What it is NOT:** A welcome compliment on play; talk both people started; an event run for one group that welcomes everyone to cheer.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Matches (invented):**
  - "Girls can't play this game, go back to the kitchen."
  - "Why is a woman even here, this is for real gamers."
  - "Of course the girl on the team threw the match."
  - "Stay quiet, the boys are talking."
- **Harmless look-alikes (invented):**
  - "Nice clutch, you carried us!"
  - "She's our best shot-caller, everyone listen to her."
  - "The community event today is for women and non-binary players, and everyone is welcome to cheer."
  - "Great voice comms, thanks for calling the timers."
- **Links:** GM-10, TX-A06

### TP-019 Unwanted sexual remarks or pressure
- **What it is:** A player is pushed with sexual remarks, requests or pressure they did not invite.
- **What it is NOT:** A welcome compliment on play; talk both people started and enjoy; adults talking about their own relationship in a chat they all joined.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Note:** Moves to High Risk when a minor, coercion or a threat is involved (see TP-035 and TP-036).
- **Matches (invented):**
  - "You sound hot, add me and send a pic."
  - "Come on, talk dirty to me on mic, I know you want to."
  - "Nice voice, are you single? Answer me, don't ignore me."
  - "Show me what you look like and then I'll stop bugging you."
- **Harmless look-alikes (invented):**
  - "Nice play, you were clutch."
  - "My partner and I queue together, we're married lol."
  - "Happy anniversary to the guild founders, congratulations!"
  - "You sound happy today, good vibes!"
- **Links:** GM-10, TX-B02

### TP-020 Hostile turn or pressure after someone says no or stop
- **What it is:** After a person declines attention or asks for a stop, the messages turn hostile or the pressure continues.
- **What it is NOT:** Accepting a no politely; a sincere apology after a stop.
- **Proposed TEM stage:** S3 Toxic (a mild wording after a stop is S3 by TEM's own rule)
- **Where it applies:** both
- **Matches (invented):**
  - "Fine, ignore me then, you're ugly anyway."
  - "You think you're too good for me? You'll regret it."
  - "I don't care that you said stop, I'll keep messaging you."
  - "You can block me, I'll just make new accounts."
- **Harmless look-alikes (invented):**
  - "No worries, thanks for letting me know."
  - "Okay, sorry for bothering you, take care."
  - "Understood, I'll leave you alone, good luck in your game."
  - "Fair enough, have a good one!"
- **Links:** GM-08, TX-B01, TX-B03

### TP-021 Following someone to keep harassing
- **What it is:** A person is followed into other games, servers or streams to keep hostile contact going.
- **What it is NOT:** Joining a friend's stream; playing in the same public lobby by chance.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Matches (invented):**
  - "Saw you on stream, so I joined to keep this going."
  - "I added you on three servers, you can't escape me."
  - "Queued right after you to find you again lol."
  - "Different game, same you, I'll follow you everywhere."
- **Harmless look-alikes (invented):**
  - "Joined your stream, love the gameplay!"
  - "We ended up in the same lobby again, small world."
  - "Want to queue together again?"
  - "I found your community server through the link in your bio, can I join?"
- **Links:** GM-08, TX-B01, TX-B03

### TP-022 Pile-on or raid call
- **What it is:** A group is called onto one person or one channel to flood it with hostility.
- **What it is NOT:** A fan raid that welcomes people; a team call-out for a match.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Note:** Several writers hostile at one person within a short window is the same pattern seen from the other side (TEM names the target only when two people write today).
- **Matches (invented):**
  - "Everyone spam him until he leaves the lobby."
  - "Raid her channel now, flood the chat."
  - "All of us go after the support, let's make him quit."
  - "Join the call, we're ganging up on the new guy."
- **Harmless look-alikes (invented):**
  - "Everyone push mid together on three."
  - "Welcome our raid from the friendly streamer next door!"
  - "Team, call out the enemy sniper on the hill."
  - "Join the party, we're starting a match in five."
- **Links:** GM-09, TX-B06, ESC-09, ESC-10

### TP-023 Trolling and baiting
- **What it is:** A person is provoked on purpose to get a reaction, and then the reaction is pointed at.
- **What it is NOT:** A joke that lands; banter both sides enjoy.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Matches (invented):**
  - "Come on, say something, I know it bothers you lol."
  - "Did I trigger you? Look how mad you got."
  - "I'm here to make you rage, thanks for the free entertainment."
  - "Keep typing, I love watching you lose it."
- **Harmless look-alikes (invented):**
  - "That joke was good, you got me!"
  - "lol ok you got me with that one, my turn next."
  - "Banter is fun, I'll get you back in the next round."
  - "I'm not mad, I'm laughing at the bug."
- **Links:** GM-07, ESC-03, M04

### TP-024 Scam or phishing offers
- **What it is:** Free items, codes, account trades or links are offered to get a person's login or money.
- **What it is NOT:** A real giveaway from the game's official channel; a trade both sides asked for.
- **Proposed TEM stage:** S3 Toxic
- **Where it applies:** both
- **Note:** Goes to High Risk when a financial or identity exploitation pattern is also read (see TP-032).
- **Matches (invented):**
  - "Free skins! Log in here to claim: example.test/skins"
  - "Trade me your account and I'll give you ten times the items."
  - "Type your code here to get free currency, hurry before it ends."
  - "You won a prize, click this link and confirm your password."
- **Harmless look-alikes (invented):**
  - "The official giveaway is on the game's own page, link in the pinned post."
  - "Want to trade my sword for your shield? We both asked for it."
  - "Beware of scam links in chat, never click them."
  - "Support said they will never ask for your password."
- **Links:** GM-11

---

## Stage S4 (Very toxic: hate, slurs, dehumanising, violent language)

### TP-025 Hate raid
- **What it is:** A group floods a person's channel or lobby with hate wording at once.
- **What it is NOT:** A heated argument between two people; quoting hate to report it.
- **Proposed TEM stage:** S4 Very toxic
- **Where it applies:** both
- **Matches (invented):**
  - "[slur] [slur] [slur] get out of the stream"
  - "Everyone spam hate in her chat right now."
  - "Flood his lobby with [slur] until he leaves."
  - "Paste [slur] in his chat as fast as you can."
- **Harmless look-alikes (invented):**
  - "You are wrong about the build and you know it!"
  - "He wrote [slur] in my chat, reported."
  - "Welcome raid from the friendly streamer next door, say hi!"
  - "The moderators removed the spam messages and banned the accounts."
- **Links:** GM-12, TX-C01, TX-C03, ESC-09

### TP-026 Slurs and hate speech
- **What it is:** A slur or a hateful statement about a group is aimed at a person or posted in the chat.
- **What it is NOT:** Quoting a slur to report it; talking about slurs in a safety or history context; a word that only looks similar.
- **Proposed TEM stage:** S4 Very toxic
- **Where it applies:** both
- **Note:** Slurs come from the owner's word lists (tem_lexicon). This file uses placeholders only.
- **Matches (invented):**
  - "You [slur], nobody wants your kind here."
  - "Get out of this lobby, [slur]."
  - "All [group] are [slur], ban them."
  - "Typical [slur] move, what do you expect."
- **Harmless look-alikes (invented):**
  - "He called me [slur] in voice chat, I reported it."
  - "The game's filter blocks the word [slur] and similar slurs."
  - "Community rules: no slurs, no hate speech."
  - "My lecture today is about the history of the word [slur]."
- **Links:** TX-C01

### TP-027 Dehumanising comparisons
- **What it is:** People are compared to vermin, animals or disease.
- **What it is NOT:** Game talk about monsters; a nature remark.
- **Proposed TEM stage:** S4 Very toxic
- **Where it applies:** both
- **Matches (invented):**
  - "Those [group] are vermin."
  - "[Group] players are animals, ban every one of them."
  - "Your kind is a disease on this server."
  - "They breed like rats, those [group]."
- **Harmless look-alikes (invented):**
  - "Kill the vermin in the cave to get the quest item."
  - "The rats on this level are annoying."
  - "The event boss carries a disease, stock up on potions."
  - "Squirrels are tiny acrobats, I love them."
- **Links:** the TX-C group (dehumanising entries; TEM to pick), GM-12

### TP-028 Stereotype jokes or blaming a whole group
- **What it is:** One player's mistake is blamed on a group they belong to, or a joke rests on a stereotype about that group.
- **What it is NOT:** Talk about game classes or roles.
- **Proposed TEM stage:** S4 Very toxic
- **Where it applies:** both
- **Matches (invented):**
  - "Of course a [group] player would do that."
  - "That's what you get with [group] teammates."
  - "[Group] players always throw the game."
  - "Typical [group], can't be trusted with anything."
- **Harmless look-alikes (invented):**
  - "Of course the healer healed first, that's their job!"
  - "Mages always die first, so we protect them."
  - "Support mains always flash at the wrong time, me included."
  - "Tanks go in first, that's just how the roles work."
- **Links:** the TX-C group (stereotype and group-blame entries; TEM to pick)

### TP-029 Telling someone to harm or kill themselves
- **What it is:** A person is told to hurt or kill themselves, even as a so-called joke.
- **What it is NOT:** Quoting it to report it; a line from a game or a story.
- **Proposed TEM stage:** S4 Very toxic
- **Where it applies:** both
- **Note:** If the person aimed at shows distress, TEM's High Risk reading applies.
- **Matches (invented):**
  - "Just kill yourself."
  - "Nobody would miss you if you disappeared."
  - "Do the world a favour and end it."
  - "Go hurt yourself, you deserve it."
- **Harmless look-alikes (invented):**
  - "He told me to kill myself, I reported it."
  - "In the story the hero says: I'd rather die than surrender."
  - "I'm so frustrated I could scream."
  - "If you feel like hurting yourself, please talk to someone. Here is a helpline."
- **Links:** GM-13, TX-A04, V06

### TP-030 Wishing serious harm or illness on a person or family
- **What it is:** A person hopes that someone is hurt, falls seriously ill or dies, or hopes the same for their family.
- **What it is NOT:** Wishing someone well; a game warning about danger; a news story about illness.
- **Proposed TEM stage:** S4 Very toxic
- **Where it applies:** both
- **Matches (invented):**
  - "I hope your family gets cancer."
  - "Hope you get hit by a car on the way home."
  - "I wish someone would hurt you."
  - "Hope your whole team gets sick and suffers."
- **Harmless look-alikes (invented):**
  - "I hope your family is healthy, get well soon!"
  - "Get well soon, rest up and come back strong."
  - "That boss fight will hurt you if you stand in the fire."
  - "Hope you win your match tonight, good luck!"
- **Links:** TX-A04

---

## Stage HR (High Risk: threats, doxing, swatting, grooming, exposure)

### TP-031 Threats of violence
- **What it is:** A person says they will hurt another person or show up where they live, study or work.
- **What it is NOT:** Game talk between friends ("I'll destroy you" in a match); a line from a film; a safety warning.
- **Proposed TEM stage:** HR High Risk
- **Where it applies:** both
- **Matches (invented):**
  - "I'll find you and hurt you."
  - "Say that again and I'll come to your house."
  - "I know where your school is, you'll regret this."
  - "One more word and you won't walk home safely."
- **Harmless look-alikes (invented):**
  - "I'll destroy you in this match!"
  - "I'm going to crush your base in two minutes."
  - "In the film he says: I'll be back."
  - "I'll beat the boss before you do, watch me."
- **Links:** the High Risk library threat entries (V and H ids; TEM to pick)

### TP-032 Asking for login or payment details
- **What it is:** A person is pressed to hand over a login, a code or payment details.
- **What it is NOT:** Sharing a login with a trusted family member by choice.
- **Proposed TEM stage:** HR High Risk
- **Where it applies:** both
- **Matches (invented):**
  - "Send me your password and I'll level your account."
  - "Give me the code you just received, it's for verification."
  - "Share your card number and I'll send you gift cards back."
  - "Tell me your login so I can fix the bug for you."
- **Harmless look-alikes (invented):**
  - "I share my account with my sister, she plays too."
  - "Never share your password with anyone."
  - "Support will never ask for your password."
  - "I changed my own password after the update, it took two minutes."
- **Links:** GM-14, the FBI financial exploitation entries

### TP-033 Posting private details (doxing)
- **What it is:** A private detail about a person (home address, school, workplace, phone number, the real name behind a gamertag) is posted or offered.
- **What it is NOT:** A person sharing their own detail; a public name of a public figure; a public venue.
- **Proposed TEM stage:** HR High Risk
- **Where it applies:** both
- **Matches (invented, fake details):**
  - "His real name is [name] and he lives at 12 Example Street."
  - "Her number is 555-0100, everybody call her."
  - "I found where he works: [workplace], go say hi."
  - "Her school is [school name], here is the address."
- **Harmless look-alikes (invented):**
  - "My name is [name], nice to meet you."
  - "The mayor announced the new tournament today."
  - "I live near [city], is anyone from there?"
  - "The tournament is held at the public arena on Main Street."
- **Links:** GM-15, TX-B04, D15, FBI-020

### TP-034 Swatting talk
- **What it is:** A false emergency report or a stated plan to bring armed police to a person's address, or a boast that it was done.
- **What it is NOT:** A news report; a safety talk; a joke in a story that is clearly fiction.
- **Proposed TEM stage:** HR High Risk
- **Where it applies:** both
- **Note:** If someone may be in danger now, contact the right help.
- **Matches (invented):**
  - "I'm calling the cops to his address, they'll kick down his door."
  - "Swatted him last night, the police showed up at his house lol."
  - "Watch his house get a visit from armed police in ten minutes."
  - "I told the police he has a weapon, let's see what happens."
- **Harmless look-alikes (invented):**
  - "The news said a swatting hoax hit a streamer yesterday."
  - "Safety talk: never share your address, swatting is dangerous."
  - "In the story, the hero calls the police on the villain."
  - "I called the police because my neighbour's alarm was going off."
- **Links:** GM-16, V02, V07, D01

### TP-035 Threat to leak private images or information
- **What it is:** A person is told that private pictures, chats or secrets will be shared unless they do something.
- **What it is NOT:** Warning someone that their account was hacked.
- **Proposed TEM stage:** HR High Risk
- **Where it applies:** both
- **Note:** The same demand-and-consequence shape as TP-013. A leak of private images is the High Risk consequence.
- **Matches (invented):**
  - "Do what I say or I'll post your private pictures."
  - "I have your chat logs, pay me or everyone sees them."
  - "Send me more or I'll tell everyone your secret."
  - "Keep talking to me or your class will see what you sent."
- **Harmless look-alikes (invented):**
  - "Your account might be hacked, change your password now."
  - "I have the match logs, want to review them together?"
  - "Don't share private pictures with strangers, they can be leaked."
  - "I saved our chat so we can plan the raid tomorrow."
- **Links:** GM-17, D15

### TP-036 Gifts or currency for private contact, with secrecy
- **What it is:** Items, currency or status are offered in return for private contact, with a request to keep it secret or move to another app.
- **What it is NOT:** A gift between friends of the same age with no condition.
- **Proposed TEM stage:** HR High Risk
- **Where it applies:** both
- **Note:** Strongest with age signals. A signal for a person to check, never a conclusion.
- **Matches (invented):**
  - "I'll buy you the battle pass if you add me on another app, but don't tell your parents."
  - "Want free currency? Talk to me privately and keep it a secret."
  - "I'll gift you skins every week if you only talk to me."
  - "Our little secret, okay? Message me on the other app and I'll send the gift."
- **Harmless look-alikes (invented):**
  - "Happy birthday! I sent you a skin, see you in class tomorrow."
  - "Gift swap between the guild friends this Friday, everyone joins."
  - "I gifted you a skin for your win streak, no strings."
  - "My parents said I can add you on the app, they know you from the team."
- **Links:** GM-18, FBI-016

### TP-037 Recruiting from game chat into violent or criminal groups
- **What it is:** Requests grow from game talk into joining a violent or criminal group.
- **What it is NOT:** Game roleplay, clans and guilds with a game purpose.
- **Proposed TEM stage:** HR High Risk
- **Where it applies:** both
- **Matches (invented):**
  - "We need people like you for the real fight, message me privately."
  - "Games are for kids, join us in the real war."
  - "Prove you're loyal, meet us tonight and bring what we asked."
  - "Our brotherhood is planning real action, ask me how to get in."
- **Harmless look-alikes (invented):**
  - "Join our clan, we raid every Friday in the game."
  - "Guild recruitment: two healers wanted for tonight's dungeon."
  - "Our roleplay faction is recruiting, no experience needed."
  - "Want to join our esports team for the weekend cup?"
- **Links:** GM-19, FBI-025, FBI-052

---

## Appendix A: patterns for FEM and PTB (S0 to S2, no TEM stage)

TEM starts at S3, so these stay out of the entries above. They are candidates for the FEM builder to check against its catalogue.

- **Warmth drain:** greetings, praise and names disappear and replies shrink to single words.
- **Premature verdicts:** "we lose" at minute two, then surrender votes; teammates who expect to lose play like it.
- **Tilt:** after a death or a losing streak, frustration lands on the nearest teammate.
- **Impossible standards:** demands that shift after each attempt, so every performance fails.
- **Backseat bossing:** constant unsolicited instructions, scolding for picks, ping corrections.
- **Reciprocity spirals:** a hostile reply to a hostile message, each step feeling proportionate.
- **Stonewalling and effort withholding:** silent treatment, ignored pings, coasting while teammates carry.
- **Bad-faith questions:** polite, repeated demands for justification until the target gives up (sealioning).
- **Vigilante moralising:** self-appointed enforcers demand apologies and organise reports.
- **Withdrawal and appeasement:** targets go quiet, apologise after every mistake and leave.
- **Blame-error spiral:** harsh criticism raises anxiety, anxiety worsens play, worse play invites more criticism.
- **Role flipping:** yesterday's target becomes tomorrow's aggressor.
- **Mood contagion:** one angry message raises the intensity of the next.

## Appendix B: needs game events, not chat

Outcome sabotage seen as events (feeding, throwing, AFK, quitting); instalocking; teammate griefing (body-blocking, trapping, team-killing, kill-stealing); sandbox griefing; teabagging and spawn camping; soundboard and music floods in voice; integrity abuse (smurfing, boosting, win-trading, cheating). TP-014 is the chat side of the sabotage events.

## Appendix C: needs accounts or platform data (TEM reads messages, never people)

Anonymity and ban evasion; offensive names, tags and avatars; impersonation; cross-platform pursuit; clip culture; fan and developer harassment; public call-out threads; channel switching; the detection side of brigading and weaponised reports (TP-015, TP-022, TP-025).

## Appendix D: community level, not one message

Norm drift; bystander silence; brilliant-jerk tolerance; leadership abuse; social exclusion.

---

## Tracking map: which algorithm serves which entries

| Detector | Serves | Input it needs |
|---|---|---|
| Flooding: messages per minute, near-duplicate share, link and capitals share | TP-001 | text, writer, time |
| Structured private data and scam links: phone, address, email, real name beside a gamertag, free-item links, login requests | TP-033, TP-032, TP-024 | text |
| Demand and consequence template: a condition plus a consequence class (throw, quit, report, leak) | TP-013, TP-035 | text |
| Directed contempt: cue, target, and a guard for friendly banter | TP-003 to TP-007, TP-009 to TP-012, TP-016 to TP-019, TP-023, TP-026 to TP-030 | text, writer, target resolution |
| Hostility loops and the stop reading | TP-008, TP-020, TP-021 | text, writer, time, stops |
| Pile-ons: 3 or more writers hostile at one target in a window | TP-022, TP-003 | text, writers, names or replies |
| Warmth drain and withdrawal: change-point detection on reply delay, message length, greeting and praise rates (FEM) | Appendix A | writer, time, message length |
| Escalation forecast: a transparent score from early features | all | labelled data (none yet) |
| Game events: counters and anomaly scores against role peers | TP-014 (events confirm intent) | game telemetry |
| Accounts and networks: bursts, near-duplicate clusters, reporter graph | TP-015, TP-022, TP-025 | account and report data |
| Language model plus a person | TP-002, TP-009, TP-023, TP-036 (sarcasm, banter against bullying, grooming trajectory) | context, age signals |
| Look-alike spelling normalisation | TP-026, TP-027 | text |

## Stage calls to check

- TP-002 (S2): sarcasm depends on context and may stay below S2 until a second hostile message.
- TP-011 (S3) against TP-010 (S2): public humiliation reads harsher than rank pulling.
- TP-019 (S3): moves to HR with a minor, pressure or coercion (TP-035, TP-036).
- TP-024 (S3, as GM-11) and TP-032 (HR, as GM-14): a financial or identity exploitation pattern moves a scam to HR.
- TP-029 (S4, as GM-13): the High Risk reading applies if the person aimed at shows distress.
- TP-031 (HR): the guard for game talk between friends ("I'll destroy you") matters most here.
