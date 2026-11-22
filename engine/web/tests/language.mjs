// Plain-language check. Lists every user-visible string that is long or uses jargon.
// Run: node web/tests/language.mjs [extra folder or file to scan, e.g. ../server/ptb_app]
// Exits 1 when a jargon word is found in the web UI text, when a sentence in it is longer than MAX_WORDS, or when an old name is still on the page.
// Long sentences are listed (top 12) so a person can judge them. The words for the sensitivity meter are held to two short lines per level.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, dirname, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const JARGON = [/\bcues?\b/i, /\bspecs?\b/i, /hand-?offs?/i, /\bcandidates?\b/i, /\btiers?\b/i, /\bin context\b/i, /\bshadow\b/i, /\bbands?\b/i, /\bthreshold\b/i, /\bheuristic/i, /\bassess(ed|able|ment)?\b/i, /\bvalidated\b(?!\.| here| yet)/i,
  /\bOCR\b/, /\boptical\b/i, /\bcompil(e|es|ed|ing|er)\b/i, /\bbounding\b/i, /\bswiftc?\b/i, /\bVision framework\b/i];        // pictures: the page says "read the words in pictures", never how it is done
const ALLOWED = [/not validated/i, /nothing here is validated/i, /is not validated/i]; // "validated" is a principle statement and stays
JARGON.push(/\bverdicts?\b/i, /\bheld-?out\b/i, /\bblind(-first)?\b/i);
JARGON.push(/\baccuracy\b/i, /\bproves\b/i, /\bdiagnos/i);                                          // the page measures agreement and never says "accuracy"; it never says a chat "proves" anything or "diagnoses" anyone                                  // review: the page says "answer" and "held back", and never "blind review"
const MAX_WORDS = 26;                                                 // fewer words: no sentence in the page text is longer than this (the server's own text is held to 30 in the Python tests)
// The tick inside Ask Felixa is the server's sentence, letter for letter (main.py _consent), so the page may not shorten it (39 words with the Claude login, 35 without). The page and the server are pinned to each other in wave2_checks.mjs.
const THE_SERVERS = [/^My questions in this chat, and a summary of my file and results, are sent to (?:Anthropic( through my Claude login)?|OpenAI), with the people shown as P1 and P2 \(a nickname or another spelling goes as I type it\)\.$/];
const OLD_NAMES = [/how careful should felixa/i, /how thorough should the ai/i, /\bQuick or Thorough\b/, /\bThorough\b/, /'Quick'|"Quick"/];   // the meter replaced "How careful", Screening and In-depth replaced Quick and Thorough

function walk(p, out = []) {
  const st = statSync(p);
  if (st.isDirectory()) { for (const f of readdirSync(p)) if (!/^(node_modules|tests|assets|\.|__pycache__)/.test(f)) walk(join(p, f), out); }
  else if (/(safety_(reads|library)|showcase_result)\.json$/.test(p)) { /* reference definitions copied from the Felixa library (the High Risk page, "The 55 alerts" and "What it reads"): shown as reference, in the library's own words */ }
  else if (['.js', '.mjs', '.html', '.json', '.py'].includes(extname(p))) out.push(p);
  return out;
}
// The strings of a JavaScript file, found by reading it the way the language does: comments and regular expressions are skipped, '...' "..." and `...` are read to their own closing mark (an apostrophe inside "..." does not
// open a string), and a `${...}` inside a template is read as code and shows as X in the text. One regular expression over the whole file got this wrong as soon as a quote sat inside another kind of quote, and then
// whole stretches of text (the Empathy window) were never looked at (found by the test review of 2026-11-02).
function jsStrings(src) {
  const out = [], n = src.length;
  const regexOk = (last) => last === '' || '(,=:[!&|?{};+-*%<>~^'.includes(last);
  function quoted(q, i) {                               // src[i] is the opening mark; returns the index after the closing one
    let j = i + 1, text = '';
    while (j < n && src[j] !== q && src[j] !== '\n') { if (src[j] === '\\' && j + 1 < n) { text += src[j] + src[j + 1]; j += 2; } else text += src[j++]; }
    if (src[j] === q) { out.push(text); j++; }
    return j;
  }
  function template(i) {
    let j = i + 1, text = '';
    while (j < n && src[j] !== '`') {
      if (src[j] === '\\' && j + 1 < n) { text += src[j] + src[j + 1]; j += 2; }
      else if (src[j] === '$' && src[j + 1] === '{') { j = code(j + 2, true); text += 'X'; j++; }
      else text += src[j++];
    }
    out.push(text);
    return j + 1;
  }
  function code(i, untilBrace) {                         // returns the index of the closing brace when untilBrace, else the end
    let depth = 0, last = '';
    while (i < n) {
      const c = src[i], d = src[i + 1];
      if (c === '/' && d === '/') { const e = src.indexOf('\n', i); i = e < 0 ? n : e; continue; }
      if (c === '/' && d === '*') { const e = src.indexOf('*/', i + 2); i = e < 0 ? n : e + 2; continue; }
      if (c === "'" || c === '"') { i = quoted(c, i); last = c; continue; }
      if (c === '`') { i = template(i); last = c; continue; }
      if (c === '/' && regexOk(last)) {                  // a regular expression: skip to its closing slash (a slash inside [...] does not close it), then the flags
        let j = i + 1, cls = false;
        while (j < n && src[j] !== '\n' && (cls || src[j] !== '/')) { if (src[j] === '\\') j++; else if (src[j] === '[') cls = true; else if (src[j] === ']') cls = false; j++; }
        i = j + 1; while (/[a-z]/i.test(src[i] || '')) i++;
        last = ')'; continue;
      }
      if (c === '{') depth++;
      if (c === '}') { if (untilBrace && depth === 0) return i; depth--; }
      if (!/\s/.test(c)) last = c;
      i++;
    }
    return i;
  }
  code(0, false);
  return out.filter((t) => t.length >= 12);
}
function strings(file) {
  const src = readFileSync(file, 'utf8'), ext = extname(file), out = [];
  if (ext === '.json') { const walkJ = (v, k) => { if (typeof v === 'string') { if (!/^(id|key|keys|default_model|format|filename|upload_id|state|stage|categories|flag_keys|at|from|to)$/.test(k || '')) out.push(v); } else if (v && typeof v === 'object') for (const [kk, c] of Object.entries(v)) walkJ(c, kk); }; try { walkJ(JSON.parse(src)); } catch { /* not JSON */ } return out; }
  if (ext === '.html') { for (const m of src.matchAll(/>([^<>]{12,})</g)) out.push(m[1].trim()); for (const m of src.matchAll(/(?:content|title|aria-label)="([^"]{12,})"/g)) out.push(m[1]); return out; }
  if (ext === '.js' || ext === '.mjs') return jsStrings(src).map((t) => t.replace(/\$\{[^}]*\}/g, 'X'));
  const code = src.replace(/#.*$/gm, '');
  for (const m of code.matchAll(/'((?:[^'\\\n]|\\.){12,})'|"((?:[^"\\\n]|\\.){12,})"|`((?:[^`\\]|\\.){12,})`/g)) out.push((m[1] || m[2] || m[3]).replace(/\$\{[^}]*\}/g, 'X'));
  return out;
}
const looksLikeText = (s) => /[a-z]{3,} [a-z]{2,}/i.test(s) && !/^(https?:|[./#\w-]+\.(js|css|png|json)\b)/.test(s) && !/[{};=<>]|=>|\bfunction\b|\bimport\b|^M[\d.\- ]/.test(s) && !/^[a-z_:-]+( [a-z_:-]+)*$/.test(s) || /[.!?]$/.test(s) && /\s/.test(s);

const targets = [root, ...process.argv.slice(2).map((p) => join(process.cwd(), p))];
const all = [];
for (const t of targets) for (const f of walk(t)) for (const s of strings(f)) if (looksLikeText(s)) all.push({ f: f.replace(root + '/', ''), s, web: f.startsWith(root) });
const sentences = [];
for (const { f, s, web } of all) for (const sent of s.split(/(?<=[.!?])\s+|\\n|\n/)) { const w = sent.trim().split(/\s+/).filter(Boolean).length; if (w) sentences.push({ f, sent: sent.trim(), w, web }); }
sentences.sort((a, b) => b.w - a.w);
console.log(`Scanned ${all.length} strings in ${new Set(all.map((x) => x.f)).size} files.\nLongest sentences:`);
for (const x of sentences.slice(0, 12)) console.log(`  ${String(x.w).padStart(2)} words  ${x.f}: ${x.sent.slice(0, 150)}`);
let bad = 0;
for (const { f, s, web } of all) {
  const text = ALLOWED.reduce((t, a) => t.replace(a, ''), s);
  for (const re of JARGON) if (re.test(text)) { console.log(`JARGON ${re}  ${f}: ${s.slice(0, 110)}`); if (web) bad++; }
}
for (const x of sentences) if (x.web && x.w > MAX_WORDS && !THE_SERVERS.some((re) => re.test(x.sent))) { console.log(`LONG ${x.w} words  ${x.f}: ${x.sent.slice(0, 110)}`); bad++; }
for (const { f, s, web } of all) if (web) for (const re of OLD_NAMES) if (re.test(s)) { console.log(`OLD NAME ${re}  ${f}: ${s.slice(0, 110)}`); bad++; }
// the meter: two short lines for each level, in the page text and in the mock options
{
  const opt = JSON.parse(readFileSync(join(root, 'mock/options.json'), 'utf8')), words = (t) => String(t).trim().split(/\s+/).length;
  for (const l of opt.sensitivities || []) {
    if (words(l.shows) > 8) { console.log(`LEVEL ${l.title}: "Shows" has ${words(l.shows)} words (8 at most)`); bad++; }
    if (words(l.use_when) > 16) { console.log(`LEVEL ${l.title}: "Use it when" has ${words(l.use_when)} words (16 at most)`); bad++; }
  }
}
console.log(bad ? `${bad} problem(s) in web text (jargon, long sentences, old names or long level lines)` : 'ok: no jargon words in web text, no long sentences, no old names');
process.exit(bad ? 1 : 0);
