// Reads the text of a PDF that Chrome made with "Save as PDF" (Page.printToPDF), with the place of every piece of text on its page. No package is needed: the file is a plain PDF 1.4
// (a table of objects, streams packed with zlib, fonts of type 3 or type 0 with a ToUnicode table). What it gives to the checks (print_check.mjs):
//   * readPdf(bytes): the pages, each with its size, its pieces of text (x, y from the top, width, size, letters) and the lines they make
//   * pageText(page): the text of a page, one line after the other, top to bottom
//   * overlaps(page): text printed on top of other text (what a page break that splits a grid or a flex box did)
//   * lastInk(page), firstInk(page): how far down and how far up the page the text goes, to find a page that is nearly empty in the middle of the report
// It reads what Chrome writes. It is not a general PDF reader (no encryption, no object streams, no text that is not in a Chrome font).
import { inflateSync } from 'node:zlib';

const num = (s) => Number.parseFloat(s);

// ---------- the objects of the file ----------
function readObjects(buf) {
  const s = buf.toString('latin1');
  const objs = new Map();
  const re = /(\d+) (\d+) obj\b/g;
  let m;
  while ((m = re.exec(s))) {
    const start = m.index + m[0].length;
    const end = s.indexOf('endobj', start);
    const st = s.indexOf('stream', start);
    let dict, data = null, next;
    if (st !== -1 && (end === -1 || st < end)) {
      dict = s.slice(start, st);
      let from = st + 6;
      if (s[from] === '\r') from++;
      if (s[from] === '\n') from++;
      const len = /\/Length (\d+)(?! \d+ R)/.exec(dict);
      const to = len ? from + Number(len[1]) : s.indexOf('endstream', from);
      data = buf.subarray(from, to);
      if (/\/FlateDecode/.test(dict)) { try { data = inflateSync(data); } catch { data = null; } }
      next = s.indexOf('endobj', to);
    } else { dict = s.slice(start, end); next = end; }
    objs.set(Number(m[1]), { dict, data });
    re.lastIndex = next === -1 ? s.length : next;
  }
  return objs;
}
const ref = (txt, key) => { const m = new RegExp(`/${key}\\s+(\\d+) 0 R`).exec(txt); return m ? Number(m[1]) : null; };
const array = (txt, key) => { const m = new RegExp(`/${key}\\s*\\[([^\\]]*)\\]`).exec(txt); return m ? m[1].trim().split(/\s+/).filter(Boolean) : null; };

// the order of the pages: follow the page tree from the catalog
function pageList(objs) {
  const trailerRoot = (() => { for (const [, o] of objs) { const m = /\/Type\s*\/Catalog/.exec(o.dict); if (m) return o; } return null; })();
  const out = [];
  const walk = (n) => {
    const o = objs.get(n); if (!o) return;
    if (/\/Type\s*\/Pages\b/.test(o.dict)) { const kids = /\/Kids\s*\[([^\]]*)\]/.exec(o.dict); if (kids) for (const k of kids[1].matchAll(/(\d+) 0 R/g)) walk(Number(k[1])); } else out.push(n);
  };
  walk(ref(trailerRoot ? trailerRoot.dict : '', 'Pages'));
  return out;
}

// ---------- the fonts: widths and the letters behind the codes ----------
// A font is simple (one byte for a letter: the type 3 fonts that Chrome makes of the fonts of a Mac, and others) or composite, type 0 (two bytes for a letter, the widths in /W).
function readFont(objs, n) {
  const f = objs.get(n); if (!f) return null;
  const first = Number((/\/FirstChar\s+(\d+)/.exec(f.dict) || [0, 0])[1]);
  const fm = array(f.dict, 'FontMatrix');
  let widths = array(f.dict, 'Widths');
  if (!widths) { const r = ref(f.dict, 'Widths'); const w = r && objs.get(r); if (w) widths = w.dict.replace(/[[\]]/g, ' ').trim().split(/\s+/).filter(Boolean); }
  let cid = null;
  if (/\/Subtype\s*\/Type0\b/.test(f.dict)) {
    const d = /\/DescendantFonts\s*\[\s*(\d+) 0 R/.exec(f.dict);
    const desc = d ? (objs.get(Number(d[1])) || { dict: '' }).dict : f.dict;
    const dw = /\/DW\s+([\d.]+)/.exec(desc);
    const map = new Map();
    const w = /\/W\s*\[([\s\S]*)\]\s*(?:\/|>>|$)/.exec(desc);
    if (w) {
      const t = w[1].match(/\[[^\]]*\]|[\d.]+/g) || [];
      for (let i = 0; i < t.length;) {
        const c0 = num(t[i]);
        if (t[i + 1] && t[i + 1][0] === '[') { t[i + 1].slice(1, -1).trim().split(/\s+/).filter(Boolean).forEach((v, k) => map.set(c0 + k, num(v))); i += 2; }
        else { const c1 = num(t[i + 1]), v = num(t[i + 2]); for (let c = c0; c <= c1; c++) map.set(c, v); i += 3; }
      }
    }
    cid = { dw: dw ? num(dw[1]) : 1000, map };
  }
  const toUni = new Map();
  const tu = ref(f.dict, 'ToUnicode'), t = tu && objs.get(tu);
  if (t && t.data) {
    const txt = t.data.toString('latin1');
    for (const b of txt.matchAll(/beginbfchar([\s\S]*?)endbfchar/g)) for (const p of b[1].matchAll(/<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>/g)) toUni.set(parseInt(p[1], 16), String.fromCodePoint(...(p[2].match(/.{4}/g) || []).map((h) => parseInt(h, 16))));
    for (const b of txt.matchAll(/beginbfrange([\s\S]*?)endbfrange/g)) for (const p of b[1].matchAll(/<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>/g)) { const a = parseInt(p[1], 16), z = parseInt(p[2], 16), u = parseInt(p[3], 16); for (let c = a; c <= z; c++) toUni.set(c, String.fromCodePoint(u + c - a)); }
  }
  return { first, scale: fm ? Math.abs(num(fm[0])) : 0.001, widths: (widths || []).map(num), toUni, cid };
}

// ---------- the content of a page ----------
function tokens(str) {
  const out = [];
  const re = /\s*(?:(\((?:\\[\s\S]|[^\\()])*\))|<<|>>|<([0-9A-Fa-f\s]*)>|(\[)|(\])|\/([^\s/<>[\]()]*)|([+-]?(?:\d+\.?\d*|\.\d+))|([A-Za-z'"*]+))/gy;
  let m;
  while (re.lastIndex < str.length && (m = re.exec(str))) {
    if (m[1] !== undefined) out.push({ t: 's', v: m[1].slice(1, -1).replace(/\\([\s\S])/g, (_, c) => c) });
    else if (m[2] !== undefined) { const h = m[2].replace(/\s+/g, ''); out.push({ t: 's', v: (h.length % 2 ? `${h}0` : h).match(/../g)?.map((x) => String.fromCharCode(parseInt(x, 16))).join('') || '' }); }
    else if (m[3]) out.push({ t: '[' });
    else if (m[4]) out.push({ t: ']' });
    else if (m[5] !== undefined) out.push({ t: 'n', v: m[5] });
    else if (m[6] !== undefined) out.push({ t: 'd', v: num(m[6]) });
    else if (m[7] !== undefined) out.push({ t: 'o', v: m[7] });
    else if (m[0].trim() === '<<' || m[0].trim() === '>>') out.push({ t: 'x' });
    else break;
  }
  return out;
}
const mul = (a, b) => [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3], a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]];

function runsOf(content, fonts, height) {
  const runs = [];
  let ctm = [1, 0, 0, 1, 0, 0], tm = [1, 0, 0, 1, 0, 0], tlm = tm, font = null, size = 0, tl = 0;
  const stack = [], st = [];
  const show = (bytes) => {
    if (!font) return;
    let w = 0, text = '';
    if (font.cid) for (let i = 0; i + 1 < bytes.length; i += 2) { const c = bytes.charCodeAt(i) * 256 + bytes.charCodeAt(i + 1); w += ((font.cid.map.get(c) ?? font.cid.dw) / 1000) * size; text += font.toUni.get(c) ?? ''; }
    else for (const ch of bytes) { const c = ch.charCodeAt(0); w += (font.widths[c - font.first] || 0) * font.scale * size; text += font.toUni.get(c) ?? ''; }
    const m = mul(tm, ctm), x = m[4], y = height - m[5], k = Math.hypot(m[2], m[3]);
    runs.push({ x, y, w: w * Math.hypot(m[0], m[1]), size: size * k, text });
    tm = mul([1, 0, 0, 1, w, 0], tm);
  };
  for (const t of tokens(content)) {
    if (t.t !== 'o') { st.push(t); continue; }
    const op = t.v, a = st.filter((x) => x.t === 'd').map((x) => x.v);
    if (op === 'q') stack.push(ctm);
    else if (op === 'Q') ctm = stack.pop() || ctm;
    else if (op === 'cm' && a.length >= 6) ctm = mul(a.slice(-6), ctm);
    else if (op === 'BT') { tm = [1, 0, 0, 1, 0, 0]; tlm = tm; }
    else if (op === 'Tf') { const nm = st.find((x) => x.t === 'n'); font = nm ? fonts[nm.v] || null : null; size = a[a.length - 1] || 0; }
    else if (op === 'Tm' && a.length >= 6) { tm = a.slice(-6); tlm = tm; }
    else if ((op === 'Td' || op === 'TD') && a.length >= 2) { if (op === 'TD') tl = -a[a.length - 1]; tlm = mul([1, 0, 0, 1, a[a.length - 2], a[a.length - 1]], tlm); tm = tlm; }
    else if (op === 'T*') { tlm = mul([1, 0, 0, 1, 0, -tl], tlm); tm = tlm; }
    else if (op === 'TL' && a.length) tl = a[a.length - 1];
    else if (op === 'Tj' || op === "'" || op === '"') { const s = [...st].reverse().find((x) => x.t === 's'); if (s) show(s.v); }
    else if (op === 'TJ') {
      let inArr = false;
      for (const x of st) { if (x.t === '[') inArr = true; else if (x.t === ']') inArr = false; else if (inArr && x.t === 's') show(x.v); else if (inArr && x.t === 'd') tm = mul([1, 0, 0, 1, (-x.v / 1000) * size, 0], tm); }
    }
    st.length = 0;
  }
  return runs;
}

// Glyphs on one line that follow each other become one piece of text, so that two lines can be compared.
function chunks(runs) {
  const out = [];
  for (const r of runs) {
    if (!r.text.trim() && r.w <= 0) continue;
    const last = out[out.length - 1];
    if (last && Math.abs(last.y - r.y) < 0.6 && Math.abs(last.size - r.size) < 0.01 + last.size * 0.5 && r.x >= last.x1 - 1 && r.x - last.x1 < Math.max(last.size, r.size) * 0.9) { last.x1 = Math.max(last.x1, r.x + r.w); last.text += r.text; last.runs++; continue; }
    out.push({ x0: r.x, x1: r.x + r.w, y: r.y, size: r.size, text: r.text, runs: 1 });
  }
  return out;
}

export function readPdf(buf) {
  const objs = readObjects(buf);
  return pageList(objs).map((n) => {
    const o = objs.get(n);
    const mb = array(o.dict, 'MediaBox') || ['0', '0', '595', '842'];
    const width = num(mb[2]) - num(mb[0]), height = num(mb[3]) - num(mb[1]);
    let res = o.dict; const rr = ref(o.dict, 'Resources'); if (rr && objs.get(rr)) res = objs.get(rr).dict;
    const fonts = {};
    const fd = (/\/Font\s*<<([\s\S]*?)>>/.exec(res) || [])[1] || (() => { const r = ref(res, 'Font'); return r && objs.get(r) ? objs.get(r).dict : ''; })();
    for (const f of (fd || '').matchAll(/\/([\w.+-]+)\s+(\d+) 0 R/g)) fonts[f[1]] = readFont(objs, Number(f[2]));
    const cont = (() => { const a = /\/Contents\s*\[([^\]]*)\]/.exec(o.dict); return a ? [...a[1].matchAll(/(\d+) 0 R/g)].map((x) => Number(x[1])) : [ref(o.dict, 'Contents')]; })();
    const content = cont.map((c) => (objs.get(c)?.data || Buffer.alloc(0)).toString('latin1')).join('\n');
    const runs = runsOf(content, fonts, height);
    return { width, height, runs, chunks: chunks(runs) };
  });
}

// the text of a page, one line at a time, top to bottom
export function pageText(page) {
  const lines = [];
  for (const c of [...page.chunks].sort((a, b) => a.y - b.y || a.x0 - b.x0)) {
    const l = lines[lines.length - 1];
    if (l && Math.abs(l.y - c.y) < 3) { l.t += ` ${c.text}`; } else lines.push({ y: c.y, t: c.text });
  }
  return lines.map((l) => l.t.normalize('NFKC').replace(/\s+/g, ' ').trim()).filter(Boolean).join('\n');         // NFKC turns a ligature (fi, fl) back into its letters
}

// Text that sits on top of other text: two pieces of text whose boxes cross by more than a few points, both ways.
export function overlaps(page) {
  const bad = [];
  const cs = page.chunks.filter((c) => c.text.trim());
  const box = (c) => [c.x0, c.y - c.size * 0.72, c.x1, c.y + c.size * 0.2];
  for (let i = 0; i < cs.length; i++) {
    const a = box(cs[i]);
    for (let j = i + 1; j < cs.length; j++) {
      const b = box(cs[j]);
      const ox = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), oy = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
      if (ox > 4 && oy > 0.35 * Math.min(a[3] - a[1], b[3] - b[1])) bad.push([cs[i].text.slice(0, 40), cs[j].text.slice(0, 40), Math.round((a[1] + a[3]) / 2)]);
    }
  }
  return bad;
}

// how far down the page the text goes, as a share of the page height (0 for a page with no text)
export function lastInk(page) { return page.chunks.length ? Math.max(...page.chunks.map((c) => c.y + c.size * 0.2)) / page.height : 0; }
export function firstInk(page) { return page.chunks.length ? Math.min(...page.chunks.map((c) => c.y - c.size * 0.72)) / page.height : 1; }
