// Heated moments while the recording runs. The speech is turned into text on this device, a few seconds at a time, and read with the word rules (the
// same kind of list as rules.py: English, no context); a voice that turns much louder than it has been counts too. Nothing is sent anywhere, and the
// text is not kept. A signal to look, not a verdict: a word can be misheard, quoted or joked.
import { step } from './report.js?live=1';
import { pipeline, env, AutoModel, AutoProcessor } from './transformers.js';

env.allowLocalModels = false;
env.remoteHost = new URL('../../whisper-models/', import.meta.url).href;
env.useBrowserCache = true;
env.useWasmCache = false;
env.backends.onnx.wasm.wasmPaths = { mjs: new URL('./ort-wasm-simd-threaded.mjs', import.meta.url).href, wasm: new URL('./ort-wasm-simd-threaded.wasm', import.meta.url).href };
env.backends.onnx.wasm.numThreads = 1;
env.backends.onnx.wasm.proxy = false;

// a short pause ends a piece: in a quick exchange a longer one held two people, and the whole piece took one person's name
const LONGEST = 4, LEAST = 0.8, GAP = 0.3;

// Who said these words: a fingerprint of the voice in the same piece of sound the words were read from, so a line never takes another person's name.
// At least NEW alike is a voice already heard (two readers measured near 0, one reader with themself 0.5 and more); only a piece long enough to
// judge can start a new voice.
const VOICES = 'onnx-community/wespeaker-voxceleb-resnet34-LM', NEW = 0.25, MOST = 20, TELL = 1.2;
const voices = [];                 // the sum of each speaker's fingerprints
let voice = null, last = 0;
const ears = () => voice || (voice = Promise.all([AutoProcessor.from_pretrained(VOICES), AutoModel.from_pretrained(VOICES, { dtype: 'q8', device: 'wasm' })]).catch((e) => { voice = null; throw e; }));
const unit = (v) => { let n = 0; for (const x of v) n += x * x; n = Math.sqrt(n) || 1; return Float32Array.from(v, (x) => x / n); };
async function whose(audio) {
  const [processor, net] = await ears();
  const print = unit((await net(await processor(audio))).last_hidden_state.data), long = audio.length >= TELL * 16000;
  let best = -1, score = -2;
  voices.forEach((v, i) => { const u = unit(v); let s = 0; for (let j = 0; j < u.length; j++) s += u[j] * print[j]; if (s > score) { score = s; best = i; } });
  if (score >= NEW) { voices[best] = voices[best].map((x, i) => x + print[i]); return (last = best); }
  if (long && voices.length < MOST) { voices.push(print); return (last = voices.length - 1); }
  return last;
}

let parts = [], have = 0, quiet = 0, floor, waiting = 0, chain = Promise.resolve();
let levels = [], loudFor = 0, loudSaid = -99, clock = 0;
let loud = false;      // a raised voice since the last words
const paces = [];      // for each speaker, how fast that person usually talks (words a second of voice)
let tension = 0, sent = 0, sentAt = 0;      // the live line: the same scoring as the report
function level(v) { tension = v; if (Math.abs(v - sent) >= 0.05 || (!v && sent)) { sent = v; sentAt = clock; postMessage({ level: v }); } }
// a computer with room to spare hears with the larger model (fewer misheard words); a phone keeps the small one, and so does anything the larger fails on
const ROOMY = !/iPhone|iPad|Android|Mobile/.test(navigator.userAgent) && navigator.hardwareConcurrency >= 8;
const hearer = (name) => pipeline('automatic-speech-recognition', name, { dtype: 'q8', device: 'wasm' });
let slowly = 0, asr = ROOMY ? hearer('Xenova/whisper-base').catch(() => hearer('Xenova/whisper-tiny')) : hearer('Xenova/whisper-tiny');
asr.then(() => { postMessage({ ready: true }); ears().catch(() => {}); }, () => postMessage({ failed: true }));

// T and T': the mood cools or someone shows irritation, before anyone is attacked. They lift the live line to yellow and never to red.
const EARLY = /\b(ugh|whatever|seriously|are you kidding|come on|not again|here we go again|forget it|never mind|if you say so|give me a break|you always|you never|i('m| am) (so )?(annoyed|frustrated|upset|angry|fed up|sick of))\b/i;
export const read = (text) => { const h = step(0, text, false).hits[0]; return h ? h[0] : null; };      // the report's word lists, so the two never differ

// faster or slower than this speaker's own usual pace, once three earlier things from them were heard: a naturally quick talker is not flagged
function quick(who, said, seconds) {
  const n = said.split(/\s+/).filter(Boolean).length;
  if (n < 4 || seconds < 1.5) return 0;
  const past = paces[who] || (paces[who] = []), usual = [...past].sort((x, y) => x - y)[past.length >> 1], pace = n / seconds;
  past.push(pace); if (past.length > 40) past.shift();
  if (past.length < 4) return 0;
  return n >= 6 && pace > Math.max(3.5, usual * 1.3) ? 1 : pace < Math.min(2.2, usual * 0.7) ? -1 : 0;
}

// How the voice sounds (not what it says): its pitch, its brightness (how often the wave crosses zero) and its level, each against what is usual for
// the same speaker so far. A description of the sound, not a reading of a feeling.
const usualVoice = [];
function measure(audio, level) {
  const size = 640, lags = [40, 213], pitches = [];
  for (let at = 0; at + size + lags[1] < audio.length; at += 1600) {
    let zero = 0; for (let i = 0; i < size; i++) zero += audio[at + i] * audio[at + i];
    if (zero / size < 0.0004) continue;
    let best = 0, lag = 0;
    for (let l = lags[0]; l <= lags[1]; l++) { let s = 0; for (let i = 0; i < size; i++) s += audio[at + i] * audio[at + i + l]; if (s > best) { best = s; lag = l; } }
    if (best / zero > 0.35) pitches.push(16000 / lag);
  }
  let cross = 0; for (let i = 1; i < audio.length; i++) if (audio[i] < 0 !== audio[i - 1] < 0) cross++;
  pitches.sort((a, b) => a - b);
  return { pitch: pitches.length ? pitches[pitches.length >> 1] : 0, bright: cross / audio.length, level };
}
function tone(who, now) {
  const past = usualVoice[who] || (usualVoice[who] = []), mid = (k) => { const v = past.map((p) => p[k]).filter(Boolean).sort((a, b) => a - b); return v.length ? v[v.length >> 1] : 0; };
  const against = (k) => (past.length >= 2 && now[k] && mid(k) ? now[k] / mid(k) : 1);
  const out = { pitch: against('pitch'), bright: against('bright'), level: against('level'), hz: Math.round(now.pitch) };
  past.push(now); if (past.length > 30) past.shift();
  return out;
}

async function words(audio, raised, hushed, level_) {
  const model = await asr, started = performance.now();
  const out = await model(audio, { language: 'english', task: 'transcribe' });
  // the larger model must keep up: twice slower than half the speech it reads (and over 2.5 seconds) and the small one takes over
  const took = (performance.now() - started) / 1000;
  if (ROOMY && slowly < 2 && took > Math.max(2.5, audio.length / 16000 / 2) && ++slowly === 2) asr = hearer('Xenova/whisper-tiny');
  const said = String(out.text || '').replace(/’/g, "'"), next = step(tension, said, false);
  const spoken = !!said.trim() && !/^\s*[\[(][^\])]*[\])]\s*$/.test(said), who = spoken ? await whose(audio).catch(() => last) : last;
  const speed = spoken ? quick(who, said.trim(), audio.length / 16000) : 0, fast = speed > 0;
  level(!next.hits.length && !next.calm.length && (EARLY.test(said) || fast) ? Math.max(next.tension, Math.min(4, tension + 1)) : next.tension);
  if (fast) postMessage({ kind: 'Fast talk' });
  if (spoken) { postMessage({ who, voice: tone(who, measure(audio, level_)), line: said.trim(), kinds: next.hits.map((h) => h[0]), calm: next.calm.length > 0, early: EARLY.test(said), loud: raised, fast, slower: speed < 0, quieter: hushed }); }
  const kind = read(out.text || '');
  if (kind) postMessage({ kind });
}

function flush(rate) {
  const all = new Float32Array(have); let at = 0;
  for (const p of parts) { all.set(p, at); at += p.length; }
  parts = []; have = 0;
  if (all.length < LEAST * rate || waiting > 2) return;        // the device is behind: skip rather than fall further back
  const audio = new Float32Array(Math.floor(all.length * 16000 / rate)), step = rate / 16000;
  for (let i = 0; i < audio.length; i++) { const a = Math.floor(i * step), b = Math.max(a + 1, Math.floor((i + 1) * step)); let s = 0; for (let j = a; j < b; j++) s += all[j]; audio[i] = s / (b - a); }
  let top = 0; for (const v of audio) top = Math.max(top, Math.abs(v));
  if (top > 0.005 && top < 0.6) for (let i = 0; i < audio.length; i++) audio[i] *= 0.8 / top;
  let power = 0; for (const v of all) power += v * v;
  const heardAt = Math.sqrt(power / all.length), hushed = levels.length > 40 && heardAt < [...levels].sort((a, b) => a - b)[levels.length >> 1] * 0.6;
  waiting++;
  const raised = loud; loud = false;
  chain = chain.then(() => words(audio, raised, hushed, heardAt)).catch((e) => postMessage({ error: String((e && e.message) || e).slice(0, 80) })).then(() => { waiting--; });
}

// much louder than this conversation has been: more than twice the middle level of the speech so far, for most of a second
function loudness(rms, seconds) {
  if (levels.length > 40) {
    const middle = [...levels].sort((a, b) => a - b)[levels.length >> 1];
    loudFor = rms > Math.max(0.02, middle * 1.7) ? loudFor + seconds : Math.max(0, loudFor - seconds);
    if (loudFor > 0.5 && clock - loudSaid > 8) { loudSaid = clock; loudFor = 0; loud = true; level(Math.min(10, tension + 2)); postMessage({ kind: 'Raised voice' }); }
  }
  if (!loudFor) { levels.push(rms); if (levels.length > 600) levels.shift(); }
}

self.onmessage = ({ data: { pcm, rate } }) => {
  let sum = 0; for (const v of pcm) sum += v * v;
  const rms = Math.sqrt(sum / pcm.length), seconds = pcm.length / rate;
  clock += seconds;
  floor = floor === undefined ? Math.min(rms, 0.01) : rms < floor ? rms : floor * 1.005 + 0.00002;
  if (rms > Math.max(0.006, floor * 2.5)) { parts.push(pcm); have += pcm.length; quiet = 0; loudness(rms, seconds); } else quiet += seconds;
  if (quiet > 10 && tension && clock - sentAt >= 1) level(tension < 0.2 ? 0 : tension * 0.97);      // a long silence cools it slowly
  if (have >= LONGEST * rate || (quiet >= GAP && have)) flush(rate);
};
