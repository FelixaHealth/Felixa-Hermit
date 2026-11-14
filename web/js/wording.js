// Small pieces of wording that more than one page part uses. No DOM in this file, so node can test it.

// The names of the 1 to 5 strength of a flag or a pattern. "Level" is only the meter (Level 1 to 4), so a strength is never called a level.
export const STRENGTH_NAMES = ['Low', 'Mild', 'Moderate', 'High', 'Very high'];
// "strength 3 of 5" (or 3 of 3 for a hint): the words for how strong an item is
export const strengthWords = (n, of = 5) => `strength ${n} of ${of}`;

// What the engine says under "Messages that show this". It is a description of the KIND of wording the pattern is about, with example phrases. It is not made of words taken from the message,
// so it must never be called "words that stood out". The engine says "part of the pattern" when it has no particular wording to point to.
export const CUE_LABEL = 'What this kind of wording looks like: ';
export function cueParts(cue) {
  const text = String(cue == null ? '' : cue).replace(/\s+/g, ' ').trim();
  if (!text) return null;
  if (/^part of the pattern\.?$/i.test(text)) return { label: '', text: 'This message is part of the pattern.' };
  return { label: CUE_LABEL, text };
}

/* ---------- what the page says it does with the chat: every sentence is true as measured (README, "Privacy"), and these are the words the server uses too ---------- */
// The tick on the Engine step. The server has the words (consent_text of the engine) and they win; these are the same words for the mock and for an older server.
export const TICK_CLAUDE = 'My chat text and any question I type go to Anthropic through my Claude login. People are shown as P1 and P2, but a name written inside a message goes as written, unless Incognito is on. Common emails, phone numbers, links and addresses are hidden, not every kind.';
export const TICK_ANTHROPIC = 'My chat text and any question I type go to Anthropic. People are shown as P1 and P2, but a name written inside a message goes as written, unless Incognito is on. Common emails, phone numbers, links and addresses are hidden, not every kind.';
export const TICK_OPENAI = 'My chat text and any question I type go to OpenAI. People are shown as P1 and P2, but a name written inside a message goes as written, unless Incognito is on. Common emails, phone numbers, links and addresses are hidden, not every kind.';
// The tick inside Ask Felixa: the server's words, letter for letter (main.py, _consent), so the person ticks the same words the server would ask for. If the engine entry of /api/options carries them as chat_consent_text,
// those win (chat.js); these are the same words for the mock and for a server that does not send them. The key is the engine's: claude_cli (through the Claude login) or anthropic.
export const CHAT_TICK_CLAUDE = 'My questions in this chat, and a summary of my file and results, are sent to Anthropic through my Claude login, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them.';
export const CHAT_TICK_ANTHROPIC = 'My questions in this chat, and a summary of my file and results, are sent to Anthropic, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them.';
export const CHAT_TICK_OPENAI = 'My questions in this chat, and a summary of my file and results, are sent to OpenAI, with the people shown as P1 and P2 (a nickname or another spelling goes as I type it). Short quotes are sent only if I ask for them.';
export const chatTick = (key) => (key === 'claude_cli' ? CHAT_TICK_CLAUDE : key === 'openai' ? CHAT_TICK_OPENAI : CHAT_TICK_ANTHROPIC);
// The yellow box on the Review step and the line under the engine there (audit wave 4, PG-07). They said "You ticked the box for this run" when the box was not ticked. A tick is only claimed when it is there; without it the
// box says nothing is sent and what to do. via: how the engine reaches Anthropic.
export const providerOf = (key) => (key === 'openai' ? 'OpenAI' : 'Anthropic');
export function cloudRunNote(key, ticked) {
  const who = providerOf(key), via = key === 'claude_cli' ? 'It goes through your Claude login.' : 'Your own key is used and billed.';
  return ticked
    ? { title: `Your text will be sent to ${who}`, text: `You ticked the box for this run. ${via}` }
    : { title: 'Nothing is sent until you tick the box', text: `Tick the box in the Engine step. Then your text is sent to ${who} when you run. ${via}` };
}
export const cloudEngineSub = (ticked, key) => (ticked ? `Your text is sent to ${providerOf(key)}` : 'Nothing is sent until you tick the box');
// Where an item sits in the chat, in words, for the NAME of a button for a screen reader (audit wave 4, PG-06): two flags can have the same title, so "Review this flag: Guilt appeal" said the same for both.
// The messages and the people tell them apart: "messages 15 to 17, Aisha to Tomas". No DOM here, so node can test it.
export function whereWords({ from, to, who, toward } = {}) {
  const ok = (n) => n != null && n !== '' && Number.isFinite(Number(n));
  const m = !ok(from) ? '' : !ok(to) || Number(to) === Number(from) ? `message ${from}` : `messages ${from} to ${to}`;
  const p = who ? (toward ? `${who} to ${toward}` : String(who)) : '';
  return [m, p].filter(Boolean).join(', ');
}
// The name of a control that is one of many: the visible words first and whole, then what it belongs to ("Messages that show this (3), Guilt appeal, messages 15 to 17, Aisha to Tomas").
export const named = (visible, ...parts) => [visible, ...parts.filter((x) => x != null && String(x).trim() !== '')].join(', ');
export const flagWhere = (f) => (f ? whereWords({ from: f.first_n, to: f.last_n, who: f.actor, toward: f.target }) : '');
export function patternWhere(p) {
  if (!p) return '';
  const ns = (Array.isArray(p.mechanism?.steps) ? p.mechanism.steps : []).map((s) => s && s.n).filter((n) => n != null && Number.isFinite(Number(n))).map(Number);
  const from = p.span?.from_n ?? (ns.length ? Math.min(...ns) : null), to = p.span?.to_n ?? (ns.length ? Math.max(...ns) : null);
  const names = [p.roles?.asking, p.roles?.answering].filter(Boolean);
  return whereWords({ from, to, who: names.length > 1 && names[0] !== names[1] ? `${names[0]} and ${names[1]}` : names[0] });
}
export function hintWhere(x) {
  const ev = Array.isArray(x?.evidence) ? x.evidence.filter((e) => e && e.n != null && Number.isFinite(Number(e.n))) : [];
  if (!ev.length) return '';
  const ns = ev.map((e) => Number(e.n));
  return whereWords({ from: Math.min(...ns), to: Math.max(...ns), who: ev[0].who });
}
// The hint under the question a person types on the Focus step. With word rules the words stay on this computer. With an AI engine they MAY go to it: the server keeps a question away from every model when it holds words about
// danger, or when it tells about the person with I, me or my and uses no word of the app (chat, message, question ...). Measured on 50 made-up questions with I, me, my or we: 37 stayed (74 percent), 13 went (they held words like chat, message or question; tests/test_audit2_words.py).
// So the page says "may" and "often", never "always" or "never".
export const FOCUS_HINT_RULES = 'Felixa matches your words to the closest categories on this computer.';
export const FOCUS_HINT_AI = 'Felixa matches your words to the closest categories. Words you type here may go to the AI engine you picked. A question with words like I, me or my often stays on this computer.';
// Ask Felixa answers in English. A question that is clearly in another language gets one short ready-made reply and is not sent to an AI (chat_lang.py). That check is sure or silent: on 290 made-up questions in six languages
// it turned about 95 in 100 away (Turkish 40 of 44; Hungarian 2 of 5 and Finnish 3 of 5 on small sets; the rules were tuned on that set, and on 54 fresh questions it was about half), and a language with no word list gets through,
// so the page says "usually".
export const CHAT_ASK_PLACEHOLDER = 'Type your question in English';
export const CHAT_LANG_NOTE = 'Ask in English. A question in another language usually gets a short ready-made reply and is not sent to an AI.';
// Messages with clear words about threats or self-harm are set aside by word rules, and word rules miss some (most in other languages than English, Polish and Spanish). So the page never says they are "not read" as if that were certain.
// The sentence for a run in which no category was picked (every card unticked on the Focus step): the server's note says the same (pipeline.NO_CATEGORY_NOTE) and a check keeps the two equal.
export const NO_CATEGORY_NOTE = 'No category was picked, so none was looked for. Only the tracks you ticked were read.';
// The same, said on the Review step, before anything is read.
export const NO_CATEGORY_REVIEW = 'No category was picked, so none will be looked for. Only the tracks you ticked will be read.';
export const DANGER_NOTE = 'Felixa sets aside messages that use clear words about threats or self-harm. It works best in English, Polish and Spanish, and it can miss some.';
// The page was put aside (the person went to another site) while the AI was reading: the run was stopped, and the page says so.
export const LEAVE_NOTE = 'The run was stopped when you left the page. Run it again if you want it.';
// A delete that did not work (the server said no, or did not answer): never the sentence that says it was deleted.
export const DELETE_FAILED_TOAST = 'PTB could not delete it. It forgets the chat within about an hour.';          // "about": the server drops what has expired once a minute (store.Sweeper), so the longest a chat lives is an hour and a minute (audit wave 4, R3A-CLK-01)
// Text from the server can hold a sentence that tells the reader to use the meter ("Move the meter up to see weaker signs."). Paper has no meter, so the page hides that sentence in the printed report.
// Returns the text in parts, { text, screen }: the parts put together are the text, and a part with screen true is the sentence for the screen only.
export function splitScreenOnly(text) {
  const s = String(text == null ? '' : text);
  if (!/Move the meter/i.test(s)) return [{ text: s, screen: false }];
  const parts = [];
  for (const m of s.matchAll(/[^.!?]+[.!?]*\s*/g)) {
    const screen = /^\s*Move the meter\b/i.test(m[0]), last = parts[parts.length - 1];
    if (last && last.screen === screen) last.text += m[0]; else parts.push({ text: m[0], screen });
  }
  return parts.map((p) => p.text).join('') === s ? parts : [{ text: s, screen: false }];
}
// Two files at once: the first one is read, the second one is not taken.
export const ONE_FILE_NOTE = 'Still reading the first file. Add the next one when it is done.';
// A chat file, a pasted text or a voice file has no size or time limit, so a long one is read in front of the person: what it is doing, and a Stop.
export const READING_NOTE = 'Reading on this computer.';
export const READING_LONG = 'Still reading. A long file can take a few minutes. You can stop it.';
export const READING_STOPPED = 'Stopped. Nothing was added.';
export const SOUND_NOT_READY = 'Felixa cannot turn speech into text on this computer yet.';

// Incognito (incognito.py): an option for the AI engines. Names and other personal details inside the messages are replaced before any text goes to the AI.
// The box is a row like the one in Community Health: the bold word, the lead, and the note under it. People are already letters or P1, P2 in what an AI is sent; the box adds the other names inside the messages.
export const INCOGNITO_LEAD = 'replace names and personal details before anything goes to the AI';
export const INCOGNITO_NOTE = 'Names, places and companies written inside the messages are replaced before anything goes to the AI. People are always shown as letters, or as P1, P2 and so on. It is a word list and rules, so it can miss a name, and it can hide a harmless word that looks like a name. This screen still shows your own words. Word rules send nothing anywhere. It works for every kind of file, pasted text and recordings.';
// Transcribe (transcribe.py): a voice file is turned into text on this computer.
export const TRANSCRIBE_NOTE = 'A voice file is turned into text on this computer. Nothing is sent anywhere and the sound is not kept. Check the text and add who spoke, like "Name: message".';
export const TRANSCRIBE_ROUGH = 'This language is read roughly. Please check the text carefully.';

// Teaching files from the Tracks (teach_check.js, tracks_teach.py). The tick on the Review step and the tick at the export are the server's words letter for letter (teach_routes.KEEP_TEXT and EXPORT_CONSENT_TEXT); these are the same words for the mock
// and for an older server, and a check keeps the two equal. The honest legal line and the line about the other people in the chat are in the export words.
export const TEACH_TICK = 'Keep what the AI read, so I can check it and make teaching files. The masked messages stay in memory on this computer for up to an hour. Nothing is written until I press the export button.';
export const TEACH_CONSENT = "Write teaching files on this computer. They hold whole windows of masked messages, up to 30 messages each. Names are hidden where Felixa can see them. It misses some, most often a name at the start of a message or a name in lower case. Nothing is sent anywhere. The files are for this computer only. Anthropic's terms may limit using Claude's answers to train another model. Read them before you train. Other people in the chat may not have agreed to this. Use only chats where everyone agreed.";
export const TEACH_TITLE = 'Check what the AI read';
export const TEACH_LEAD = 'Look at a few marks and say if they are right. Your answers shape the teaching files. This is optional.';
export const TEACH_NOT_SURE_NOTE = 'Not sure leaves the whole stretch of messages out of the files.';
export const TEACH_EXPORT = 'Make the teaching files';
export const TEACH_FORGET = 'Forget what was kept now';
export const TEACH_FORGOT = 'Forgotten. Your results above are the same.';
export const TEACH_NONE = 'No messages to check for this track.';
export const TEACH_MORE = 'Show more';
export const TEACH_ANSWERS = { right: 'Right', wrong: 'Wrong', not_sure: 'Not sure', add: 'Add' };
export const teachAsk = (name, marked) => (marked ? `The AI marked this message as ${name}.` : `The AI did not mark this message. Does it show ${name}?`);
// The Empathy group of the same section (the Empathy reading is a pass of its own; its rows are one message each, with the tags the AI gave it). The ten names are the owner's; the server sends them with the rows, these are for the mock and an older server.
export const TEACH_EMP_TAB = 'Empathy';
export const TEACH_EMP_LEAD = 'Each row is one message with the tags the AI gave it. Right keeps all its tags. Wrong removes all of them. Add puts on a tag the AI missed.';
export const TEACH_EMP_NONE = 'No messages to check for Empathy.';
export const TEACH_EMP_PICK = 'Which tag did the AI miss?';
export const TEACH_EMP_REPLY = 'The reply that decided it:';
export const TEACH_EMP_SAMPLE = 'Empathy windows, as they would be written:';
export const TEACH_EMP_GROUPS = { care: 'Care', failure: 'Failures', distress: 'Distress' };
export const TEACH_EMP_TAGS = { recognition: 'Emotional recognition', perspective: 'Perspective-taking', validation: 'Emotional validation', concern: 'Concern', support: 'Support', distress: 'Shows distress', 'failure:dismiss': 'Dismissing', 'failure:mock': 'Mocking', 'failure:minimize': 'Minimizing', 'failure:exploit': 'Exploiting' };
export const teachAskEmp = (tagged) => (tagged ? 'The AI gave this message these tags.' : 'The AI gave this message no tag. Did it miss one?');
