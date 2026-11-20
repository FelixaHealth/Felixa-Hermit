// Helpers of the Sources page (sources_page.js): the channel name, the plain error words and the short answer of a read.
// The text stays in the server's memory only. People show as P1, P2, P3; no names are kept.

export const CHANNEL = /^[a-z0-9_]{3,25}$/;
// What the person typed ("Twitch.tv/name", "#name", "Name") becomes the channel name.
export const channelOf = (v) => String(v || '').trim().toLowerCase().replace(/^https?:\/\//, '').replace(/^(www\.)?twitch\.tv\//, '').replace(/^#/, '').replace(/[/?#].*$/, '');
export const ERR = { bad_channel: 'That is not a Twitch channel name. Use 3 to 25 letters, numbers or _.', too_many: 'That is as many live sources as can be read at once. Stop one first.', already: 'That channel is already being read.' };
export const errText = (e) => ERR[e && e.code] || (e && e.message) || 'Something went wrong.';
export const rowText = (s) => `${s.label || s.id}: ${s.messages_in_window ?? s.messages ?? 0} messages, ${s.people ?? 0} people`;

ERR.not_enough_messages = 'This source needs at least 5 messages first.';
ERR.slow_down = 'Wait a few seconds before reading this source again.';
// The short answer for a finished run: how much was read, and the strongest finds (people are P1, P2, P3).
ERR.too_many_sources = 'That is as many sources as can be kept. Remove one first.';
ERR.unreadable = 'We could not read that. Choose a file.';
export function summaryOf(R) {
  const sm = (R && R.summary) || {}, fl = Array.isArray(R && R.flags) ? R.flags : [];
  const top = fl.slice().sort((a, b) => ((b.risk && b.risk.value) || 0) - ((a.risk && a.risk.value) || 0)).slice(0, 5)
    .map((f) => `${(f.behaviour && f.behaviour.name) || 'Find'} (${(f.risk && f.risk.level_name) || ''}): ${f.actor || '?'} to ${f.target || '?'}, ${f.occurrences || 1} times`);
  return { head: `Read ${sm.messages_read ?? 0} messages from ${(sm.participants || []).length} people with the word rules. ${fl.length ? `${fl.length} finds.` : 'Nothing found.'}`, top };
}
