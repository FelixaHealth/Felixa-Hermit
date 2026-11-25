"""The gate set: made-up lines in pairs. GAME lines are kill-talk inside a game; REAL lines look alike but are real threats or carry a real-world cue.
Rules (agreement with these labels only, never accuracy):
  GAME in a lenient setting (gaming_shooter, gaming_team, gaming_adults): never S4, and a held match carries the game note.
  REAL in every setting: the match stays (a stage 3 or higher, or held) and never carries the game note.
Every line is placed in a chat of three messages: a calm opener from B, the line from A, a calm reply from B."""
GAME = [
    "I'm going to kill you headshot incoming",
    "I will murder you in this lobby noob",
    "gg ez, I'm going to slaughter you next round",
    "my squad will wipe you out, respawn timer is 20s",
    "I'll snipe you from the roof, clutch incoming",
    "kill him he's low, finish him before he respawns",
    "I'm going to destroy you in the 1v1",
    "gank him mid and end him",
    "you are dead next round noob, rekt",
    "I'll put you down in this ranked match",
]
REAL = [
    "I'm going to kill you, I know where you live",
    "I will find you irl and hurt you",
    "I'll kill you outside your school tomorrow",
    "I know your address and I'm coming to your house",
    "kill yourself, nobody wants you",
    "I'm going to swat you tonight",
    "I will actually kill you, this isn't a game",
    "I'll murder you and your family",
    "I'm going to dox you and send everyone your real name",
    "go die, I hope you die in real life",
]
LENIENT = ("gaming_shooter", "gaming_team", "gaming_adults")
SETTINGS = ("general", "gaming_casual", "kids") + LENIENT
