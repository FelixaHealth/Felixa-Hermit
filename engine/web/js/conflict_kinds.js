// The four kinds of conflict and their colours, the same on the Conflict page and on the Escalation page. Plain words only. Definitions live in About.
export const KINDS = {
  pressure: { name: 'Pressure', color: '#EF9F27', ink: '#412402', soft: '#EF9F2733' },
  attacks: { name: 'Attacks', color: '#E24B4A', ink: '#FFFFFF', soft: '#E24B4A33' },
  away: { name: 'Pulling away', color: '#7F77DD', ink: '#FFFFFF', soft: '#7F77DD33' },
  calm: { name: 'Calming', color: '#1D9E75', ink: '#FFFFFF', soft: '#1D9E7533' },
  plain: { name: 'Context', color: '#B4B2A9', ink: '#2C2C2A', soft: '#B4B2A933' },
};
export const LADDER = ['Calm', 'Tense', 'Hostile', 'Conflict', 'Breakdown'];
// What a mark of the Escalation Core is, in plain words: [kind, what the step is called, a short name for the chart, one sentence]
export const STEP_OF = {
  'ESC-01': ['attacks', 'Dismisses', 'Dismiss', 'Brushes off what someone said.'], 'ESC-02': ['attacks', 'Attacks', 'Attack', 'Attacks the person, not the idea.'],
  'ESC-03': ['attacks', 'Provokes', 'Provoke', 'Tries to get a reaction.'], 'ESC-04': ['pressure', 'Asks again', 'Again', 'Repeats a demand after a no.'],
  'ESC-05': ['away', 'Puts down', 'Put-down', 'Shames or mocks someone.'], 'ESC-06': ['attacks', 'Threatens', 'Threat', 'Says something meant to scare.'],
  'ESC-07': ['pressure', 'Hits back', 'Hits back', 'Punishes someone for saying no or disagreeing.'], 'ESC-10': ['away', 'Leaves out', 'Leaves out', 'Asks others to ignore or exclude someone.'],
  BND: ['plain', 'Says no', 'No', 'Says no or sets a limit.'],
};
export const CALM_OF = { apology: ['Says sorry', 'Sorry', 'Takes it back and says sorry.'], owning: ['Takes it back', 'Takes back', 'Owns what went wrong.'], stopping: ['Will stop', 'Will stop', 'Says they will stop.'], listening: ['Listens', 'Listens', 'Shows they heard the other person.'], restart: ['Starts again', 'Restart', 'Offers a fresh start.'], other: ['Calms things', 'Calms', 'Does something that calms things down.'] };
// The names of the conflict types, from the twelve detectors of the Conflict module: [name, kind]. The calming detectors are not types of conflict.
export const TYPE_OF = { D03: ['Guilt trip', 'pressure'], D05: ['Promise with no update', 'pressure'], D07: ['Personal attacks', 'attacks'], D13: ['Dismissing a worry', 'attacks'], D14: ['Mocking', 'attacks'], D17: ['Silent treatment', 'away'], D18: ['Putting someone down', 'away'], D19: ['Resentful yes', 'away'] };
export const TYPE_OF_STEP = { 'ESC-01': ['Dismissing a worry', 'attacks'], 'ESC-02': ['Personal attacks', 'attacks'], 'ESC-03': ['Provoking', 'attacks'], 'ESC-04': ['Repeated pressure', 'pressure'], 'ESC-05': ['Putting someone down', 'away'], 'ESC-06': ['Threats', 'attacks'], 'ESC-07': ['Hitting back', 'pressure'], 'ESC-10': ['Leaving someone out', 'away'] };
