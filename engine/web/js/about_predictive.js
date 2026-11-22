// The About document "Predictive analytics": how the forecast is built and what it does. The numbers are read from predict_model.js, so this text cannot drift from the code.
import { h } from './dom.js';
import { WINDOW, HORIZON, MIN_WINDOWS, MIN_TESTS, DISCOUNT, PRIOR, LEVEL_CUTS, DEFAULT_WEIGHTS, WEIGHT_NAMES } from './predict_model.js';

const fold = (title, ...kids) => h('details', { class: 'ab-fold' }, h('summary', null, title), ...kids);

export function predictiveAbout() {
  const tests = (MIN_WINDOWS + HORIZON + MIN_TESTS - 1) * WINDOW;
  return h('section', { 'data-about': 'predictive', id: 'about-predictive', tabindex: '-1' },
    h('h3', null, 'Predictive analytics'),
    h('p', null, `The Predictions page forecasts the next ${HORIZON * WINDOW} messages of a chat for four things: Escalation, Conflict, Empathy and Healthy talk. Each forecast is a chance with a range, never a promise.`),
    h('p', { class: 'small muted' }, 'No forecast is 99% accurate, and none is claimed to be. Each card shows how often it was right when tested on the chat itself, next to a plain guess.'),
    fold('What it does',
      h('ul', { class: 'bul' },
        h('li', null, h('b', null, 'Escalation: '), 'the chance that the level goes higher in the next 20 messages. At the top level, the chance that it stays there.'),
        h('li', null, h('b', null, 'Conflict: '), 'the chance of a new conflict incident in the next 20 messages.'),
        h('li', null, h('b', null, 'Empathy: '), 'the chance that empathy stays as high as it was in the first half of the chat, or higher.'),
        h('li', null, h('b', null, 'Healthy talk: '), 'the chance that at least 3 of the next 4 windows are calm, with no conflict.'),
        h('li', null, h('b', null, 'Compare: '), 'the same four forecasts for several chats of one organization, side by side.'))),
    fold('What goes in',
      h('p', null, `The chat is cut into windows of ${WINDOW} messages. Each window gets a score from the readings that already exist in PTB:`),
      h('ul', { class: 'bul' }, Object.keys(DEFAULT_WEIGHTS).map((k) => h('li', null, `${WEIGHT_NAMES[k]}: weight ${DEFAULT_WEIGHTS[k] > 0 ? '+' : ''}${DEFAULT_WEIGHTS[k]}`))),
      h('p', null, `The score sets the level. Below ${LEVEL_CUTS[0]} is level 0 (calm), below ${LEVEL_CUTS[1]} is level 1 (tense), below ${LEVEL_CUTS[2]} is level 2 (hostile), and higher is level 3 (conflict). Calming signals have negative weights.`),
      h('p', null, 'The weights are judgement, not fitted numbers. You can change them on the Predictions page. The page also shows how far the Escalation forecast moves if every weight but the level is halved or doubled.'),
      h('p', null, 'High Risk is not a weight. A window with a High Risk match is always level 3, however calm the rest looks.')),
    fold('The math',
      h('p', null, h('b', null, 'Escalation. '), `Count how often a window at level i is followed by level j. Call it n(i,j). Each transition has a prior of ${PRIOR.move} for every level and ${PRIOR.stay} for staying (${PRIOR.move} plus 1.5). The row for level i is then a Dirichlet distribution with parameters prior(i,j) + n(i,j).`),
      h('p', null, `The page draws 600 sets of transition chances from those distributions. For each set it follows the next ${HORIZON} windows exactly and finds the chance of going above the current level. The forecast is the mean of the 600 chances, and the range is their 5th to 95th percentile.`),
      h('p', null, h('b', null, 'Conflict and Healthy talk. '), `Each window is a yes or no (a conflict incident, or a calm window). Recent windows count more: a window t steps back counts ${DISCOUNT}^t. The yes and no totals give a Beta distribution. The chance of at least one incident in ${HORIZON} windows is 1 minus (1 minus θ) to the power ${HORIZON}. The chance of at least 3 calm windows out of ${HORIZON} comes from the binomial tail. Both are averaged over draws of θ.`),
      h('p', null, h('b', null, 'Empathy. '), 'Empathy messages and messages read give a Beta distribution for the recent rate. It is compared with the rate of the first half of the chat, which has its own Beta distribution. The forecast is the share of draws where the recent rate is at least as high.'),
      h('p', { class: 'small muted' }, 'A small worked example: windows 0, 0, 1, 1, 2, 1, 2 give one past visit to level 2. The chance to move on to level 3 has a range of about 0 to 35%. With so little data the prior barely moves, so the range is wide.')),
    fold('How it is tested',
      h('p', null, `The chat is cut after every window from the ${MIN_WINDOWS + 1}th on. Each time the model sees only the windows before the cut, forecasts the next ${HORIZON}, and the forecast is checked against what happened.`),
      h('ul', { class: 'bul' },
        h('li', null, 'Hit rate: how often the forecast was on the right side of 50%.'),
        h('li', null, 'Plain guess: always saying the more common outcome. A forecast must beat it by 2 points to be called better.'),
        h('li', null, 'Brier score: the average of (forecast minus outcome) squared. Lower is better.')),
      h('p', null, `At least ${MIN_TESTS} tests are needed, which is about ${tests} messages. A shorter chat gets a forecast and a wide range, but no test result. A chat under ${MIN_WINDOWS * WINDOW} messages gets no forecast.`)),
    fold('What the AI does',
      h('p', null, 'The AI never sets or changes a number. It reads the last 40 messages and adds up to 3 short reasons for each card, each tied to message numbers.'),
      h('p', null, 'Code keeps a reason only if its card is known, every message number was really shown, and it holds no percentage, promise or "safe". It uses the same engine choice as High Risk: Claude through your login by default, or Ollama on this computer. Claude needs the tick that says the text goes to Anthropic.')),
    fold('What it cannot do',
      h('ul', { class: 'bul' },
        h('li', null, 'It only knows what the chat shows. A firing, a quarrel in person or a day off is invisible to it.'),
        h('li', null, 'A short chat gives a wide range. Treat a forecast as a prompt to look at the messages, not as a fact.'),
        h('li', null, 'Less likely never means safe. High Risk matches are held for a person whatever the forecast says.'),
        h('li', null, 'Nothing is stored. Forecasts are made in your browser from the result in memory, and gone when you close the page.'))));
}
