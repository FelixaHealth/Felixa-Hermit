// The Home page: the person's organization (set up once, like the setup of IdealMe Diagnostics), its groups, the latest analysis of this visit, and the way to a new analysis.
// The setup is the only thing kept, in this browser (localStorage), and only when the person saves it: a name, a few choices and the names of groups. No chat, no result and no message is ever kept here.
// It can be changed or deleted on this page. Plain words, up to 26 words in a sentence.
import { h, mount, nextId } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { announce } from './ui.js';
import { STRENGTH_NAMES } from './wording.js';
import { trackDirKey, trackDirLabel } from './live.js';
import { api } from './api.js';
import { workplaceDash, noteRecord, hasRealRuns, loadDemoResult } from './workplace_runs.js';

const KEY = 'ptb.workspace';                                                         // the single setup of the first versions: read once, then moved into the list
const KEYS = 'ptb.workspaces';
const MAX_ORGS = 12;
export const PURPOSES = [
  { key: 'organization', label: 'Organization', text: 'Groups inside one organization.' },
  { key: 'team', label: 'Team', text: 'People who work together.' },
  { key: 'community', label: 'Community', text: 'Members around shared interests.' },
];
export const KINDS = ['Company', 'Cybersecurity', 'Startup', 'Non-profit', 'Government or public body', 'School, college or university', 'Healthcare', 'Gaming studio or esports', 'Other'];
export const SIZES = ['Under 10 people', '11 to 50 people', '51 to 200 people', '201 to 1,000 people', 'Over 1,000 people'];
export const ROLES = ['Founder or CEO', 'Executive', 'Director', 'Manager', 'Team lead', 'HR or People', 'Operations', 'Customer support', 'Community admin', 'Researcher', 'Other'];
export const DEPARTMENTS = ['Leadership', 'Customer support', 'Sales', 'Marketing', 'Product', 'Engineering', 'Operations', 'HR or People', 'Finance', 'Community'];
export const GOALS = [
  { key: 'conflict', label: 'Spot conflict early' },
  { key: 'time', label: 'See how a team talks over time' },
  { key: 'support', label: 'Check how support replies feel' },
  { key: 'habit', label: 'Look at chats regularly' },
];
const LIMIT = { name: 80, about: 200, group: 60 };
const clip = (v, n) => String(v == null ? '' : v).replace(/\s+/g, ' ').trim().slice(0, n);
const pick = (v, list, fallback) => (list.includes(v) ? v : fallback);

// ---- what is kept ---------------------------------------------------------------------------------------------------------------------------------------------------------------------
export function clean(o) {
  if (!o || typeof o !== 'object') return null;
  const name = clip(o.name, LIMIT.name); if (!name) return null;
  return {
    id: clip(o.id, 20) || nextId('org'),
    purpose: pick(o.purpose, PURPOSES.map((p) => p.key), 'organization'), name, about: clip(o.about, LIMIT.about),
    kind: pick(o.kind, KINDS, 'Other'), size: pick(o.size, SIZES, SIZES[1]), role: pick(o.role, ROLES, 'Other'),
    departments: (Array.isArray(o.departments) ? o.departments : []).filter((d) => DEPARTMENTS.includes(d)).slice(0, 12),
    goals: (Array.isArray(o.goals) ? o.goals : []).filter((g) => GOALS.some((x) => x.key === g)).slice(0, 4),
    groups: (Array.isArray(o.groups) ? o.groups : []).map((g) => ({ id: clip(g && g.id, 20) || nextId('grp'), name: clip(g && g.name, LIMIT.group), type: pick(g && g.type, ['team', 'community'], 'team') })).filter((g) => g.name).slice(0, 40),
  };
}
function writeAll(a) {
  try {
    if (a.items.length) localStorage.setItem(KEYS, JSON.stringify(a)); else localStorage.removeItem(KEYS);
    localStorage.removeItem(KEY);
    return true;
  } catch { return false; }
}
// The list of organizations and the one that is active. The single setup of an earlier version becomes the first one.
function readAll() {
  try {
    const raw = JSON.parse(localStorage.getItem(KEYS) || 'null');
    if (raw && Array.isArray(raw.items)) {
      const items = raw.items.map(clean).filter(Boolean).slice(0, MAX_ORGS);
      return { active: items.some((x) => x.id === raw.active) ? raw.active : (items[0] && items[0].id) || '', items };
    }
    const old = clean(JSON.parse(localStorage.getItem(KEY) || 'null'));
    if (old) { const a = { active: old.id, items: [old] }; writeAll(a); return a; }
  } catch { /* nothing was kept */ }
  return { active: '', items: [] };
}
export function loadAll() { return readAll(); }
export function load() { const a = readAll(); return a.items.find((x) => x.id === a.active) || null; }
// Saves one organization: it replaces the one with the same id, or it is a new one and becomes the active one.
export function save(o) {
  const c = clean(o); if (!c) return false;
  const a = readAll(), i = a.items.findIndex((x) => x.id === c.id);
  if (i >= 0) a.items[i] = c; else { if (a.items.length >= MAX_ORGS) return false; a.items.push(c); a.active = c.id; }
  return writeAll(a);
}
export function setActive(id) { const a = readAll(); if (!a.items.some((x) => x.id === id)) return false; a.active = id; return writeAll(a); }
// Deletes one organization (the active one when no id is given). Another one becomes active.
export function wipe(id) {
  const a = readAll(), gone = id || a.active;
  a.items = a.items.filter((x) => x.id !== gone);
  if (!a.items.some((x) => x.id === a.active)) a.active = (a.items[0] && a.items[0].id) || '';
  writeAll(a);
}

// ---- the first setup (and a change of it) ---------------------------------------------------------------------------------------------------------------------------------------
let W = null;                                                       // the answers while the setup is open: { step, ...fields }
const blank = () => ({ step: 1, purpose: 'organization', name: '', about: '', kind: KINDS[0], size: SIZES[1], role: 'Manager', departments: [], goals: ['conflict'], error: '' });

function choice(name, value, checked, title, text, onChange, type = 'radio') {
  const input = h('input', { type, name, value, checked, on: { change: onChange } });
  return h('label', { class: 'choice' }, input, h('div', { class: 'choice-body' }, h('div', { class: 'choice-top' }, h('span', { class: 'choice-title' }, title), h('span', { class: 'choice-tick' }, icon('check'))), text ? h('p', { class: 'choice-text' }, text) : null));
}
function select(label, list, value, onChange) {
  const id = nextId('hs');
  return h('div', { class: 'field' }, h('label', { for: id }, label), h('select', { class: 'input', id, on: { change: (e) => onChange(e.target.value) } }, list.map((x) => h('option', { value: x, selected: x === value }, x))));
}

function setupBody(done) {
  const w = W;
  const steps = [
    () => h('div', null,
      h('div', { class: 'field' }, h('label', { for: 'home-name' }, 'Name of the organization'),
        h('input', { class: 'input', id: 'home-name', type: 'text', maxlength: String(LIMIT.name), value: w.name, 'aria-describedby': 'home-err', on: { input: (e) => { w.name = e.target.value; w.error = ''; } } })),
      h('div', { class: 'field' }, h('label', { for: 'home-about' }, 'In a line: what does it do? (optional)'), h('input', { class: 'input', id: 'home-about', type: 'text', maxlength: String(LIMIT.about), value: w.about, on: { input: (e) => { w.about = e.target.value; } } })),
      h('div', { class: 'home-two' }, select('Kind', KINDS, w.kind, (v) => { w.kind = v; }), select('Size', SIZES, w.size, (v) => { w.size = v; }), select('Your role', ROLES, w.role, (v) => { w.role = v; })),
      h('div', { class: 'callout' }, icon('lock'), h('div', null, h('p', null, 'Only this setup is kept, in this browser. Your chats and results are never kept. You can delete the setup on the Home page.')))),
  ];
  return steps[w.step - 1]();
}

const orgsNow = () => { const a = readAll(); return a.items.length ? a : (S.homeTemp ? { active: S.homeTemp.id, items: [S.homeTemp] } : a); };
const activeOrg = () => { const a = orgsNow(); return a.items.find((x) => x.id === a.active) || null; };

function viewSetup(ctx, editing) {
  const w = W, adding = !editing;
  const body = h('div', { class: 'home-setup' });
  const err = h('p', { class: 'field-error', id: 'home-err', role: 'alert' }, w.error);
  const leave = () => { W = null; ctx.go('workplace'); };
  const draw = (focus = true) => {
    mount(body, setupBody({ refresh: draw }), err,
      h('div', { class: 'home-actions' },
        w.step > 1 ? h('button', { class: 'btn', type: 'button', on: { click: () => { w.step -= 1; w.error = ''; draw(); } } }, icon('arrow-left'), 'Back') : (orgsNow().items.length || editing ? h('button', { class: 'btn', type: 'button', on: { click: leave } }, 'Cancel') : h('span')),
        editing ? h('button', { class: 'btn btn-ghost', type: 'button', on: { click: () => { wipe(w.id); if (S.homeTemp && S.homeTemp.id === w.id) S.homeTemp = null; leave(); announce('The organization was deleted.'); } } }, icon('trash'), 'Delete organization') : null,
        h('button', { class: 'btn btn-primary', type: 'button', on: { click: next } }, 'Finish', icon('check'))));
    err.textContent = w.error;
    if (focus) (body.querySelector('input, select, button.chip-btn') || body).focus({ preventScroll: true });
  };
  function next() {
    if (w.step === 1 && !clip(w.name, LIMIT.name)) { w.error = 'Type a name to go on.'; err.textContent = w.error; document.getElementById('home-name')?.setAttribute('aria-invalid', 'true'); document.getElementById('home-name')?.focus(); return; }
    const old = editing ? orgsNow().items.find((x) => x.id === w.id) : null;
    const entry = { ...w, groups: (old && old.groups) || [] };
    const c = clean(entry), ok = save(c);
    W = null;
    announce(ok ? 'Your organization is saved in this browser.' : 'Your organization could not be saved in this browser. It is used until you close the page.');
    if (!ok) S.homeTemp = c;
    ctx.go('workplace');
  }
  draw(false);
  return { body, hideFoot: true, eyebrow: adding ? 'New organization' : 'Change your organization', meta: { title: adding ? 'Add an organization' : 'Your organization', lead: 'Set it up once. It is kept only in this browser.' } };
}

// ---- the Workplace page: the organizations, with their teams and communities -------------------------------------------------------------------------------------------------------
const TYPES = [{ key: 'team', label: 'Team', ico: 'users', add: 'Add a team', ph: 'Name of the team' }, { key: 'community', label: 'Online community', ico: 'message', add: 'Add an online community', ph: 'Name of the community' }];
const typeOf = (k) => TYPES.find((t) => t.key === k) || TYPES[0];
const tile = (ico, on) => h('span', { class: `wp-tile${on ? ' on' : ''}`, 'aria-hidden': 'true' }, icon(ico));

// A made-up organization to try the pages with. It is the setup of an organization like any other (kept only in this browser, deleted from Workplace), and it is named "(demo)".
export const DEMO_ORG = { name: 'Sentinel Cyber Group (demo)', about: 'A made-up cybersecurity firm, for trying PTB.', kind: 'Cybersecurity', size: '51 to 200 people', role: 'Manager', purpose: 'organization', goals: ['conflict', 'time'],
  groups: [{ name: 'SOC Analysts', type: 'team' }, { name: 'Incident Response', type: 'team' }, { name: 'Sentinel Community', type: 'community' }] };
export const hasDemoOrg = () => orgsNow().items.some((x) => x.name === DEMO_ORG.name);
export function addDemoOrganization() {
  const have = orgsNow().items.find((x) => x.name === DEMO_ORG.name);
  if (have) return setActive(have.id);
  const c = clean(DEMO_ORG);
  if (!save(c)) { S.homeTemp = c; return false; }
  return true;
}
export function openAddOrganization() { W = { ...blank(), id: '', error: '' }; }
export function openEdit(id) { const o = (id && orgsNow().items.find((x) => x.id === id)) || activeOrg(); W = o ? { ...blank(), ...o, step: 1, error: '' } : { ...blank(), id: '' }; }

function groupsOf(ctx, o) {
  const list = o.groups.length ? h('ul', { class: 'wp-list' }, o.groups.map((g) => h('li', null,
    h('span', { class: 'wp-ico', 'aria-hidden': 'true' }, icon(typeOf(g.type).ico)),
    h('span', { class: 'wp-main' }, h('span', { class: 'wp-name' }, g.name), h('span', { class: 'wp-sub' }, typeOf(g.type).label)),
    h('button', { class: 'btn btn-ghost btn-sm wp-x', type: 'button', 'aria-label': `Remove ${g.name}`, on: { click: () => { save({ ...o, groups: o.groups.filter((x) => x.id !== g.id) }); ctx.go('workplace'); } } }, icon('x'))))) : null;
  const box = h('div', { class: 'wp-addbox' });
  const gid = nextId('hg');
  const close = (back) => { mount(box); back?.focus(); };
  const open = (t, btn) => {
    if (box.firstChild) close();
    const form = h('form', { class: 'home-add', on: { submit: (e) => { e.preventDefault(); const v = clip(e.target.elements.g.value, LIMIT.group); if (!v) { e.target.elements.g.focus(); return; } save({ ...o, groups: [...o.groups, { id: nextId('grp'), name: v, type: t.key }] }); ctx.go('workplace'); } } },
      h('label', { class: 'sr-only', for: gid }, t.ph), h('input', { class: 'input', id: gid, name: 'g', type: 'text', maxlength: String(LIMIT.group), placeholder: t.ph }),
      h('button', { class: 'btn btn-primary', type: 'submit' }, icon('plus'), 'Add'), h('button', { class: 'btn', type: 'button', on: { click: () => close(btn) } }, 'Cancel'));
    mount(box, form); document.getElementById(gid).focus();
  };
  const links = h('div', { class: 'wp-links' }, TYPES.map((t) => { const b = h('button', { class: 'wp-link', type: 'button', on: { click: () => open(t, b) } }, icon('plus'), t.add); return b; }));
  return h('div', { class: 'wp-groups' }, list, box, links);
}

export function viewWorkplace(ctx) {
  if (W) return viewSetup(ctx, !!W.id && orgsNow().items.some((x) => x.id === W.id));
  const a = orgsNow();
  const add = h('button', { class: 'wp-add', type: 'button', on: { click: () => { openAddOrganization(); ctx.go('workplace'); } } }, h('span', { class: 'wp-plus', 'aria-hidden': 'true' }, icon('plus')), 'Add organization');
  const demo = h('button', { class: 'wp-add wp-demo', type: 'button', 'data-demo': 'org', on: { click: () => { addDemoOrganization(); ctx.go('workplace'); announce('The demo organization was added. Its chat is being read.'); ctx.runDemo(); } } }, h('span', { class: 'wp-plus', 'aria-hidden': 'true' }, icon('sparkle')), 'Load the demo organization');
  const cards = a.items.map((o) => {
    const on = o.id === a.active, n = o.groups.length;
    const meta = [o.kind, o.size.replace(' people', ' people'), n ? `${n} ${n === 1 ? 'group' : 'groups'}` : ''].filter(Boolean).join(' · ');
    const edit = h('button', { class: 'btn btn-sm', type: 'button', 'aria-label': `Edit ${o.name}`, on: { click: () => { openEdit(o.id); ctx.go('workplace'); } } }, icon('edit'), 'Edit');
    const use = on ? h('span', { class: 'wp-tag' }, 'Active') : h('button', { class: 'btn btn-sm', type: 'button', 'aria-label': `Use ${o.name}`, on: { click: () => { setActive(o.id); ctx.go('workplace'); announce(`${o.name} is now the active organization.`); } } }, 'Use this one');
    return h('section', { class: `wp-card${on ? ' on' : ''}`, 'aria-label': o.name, 'data-active': String(on) },
      h('div', { class: 'wp-head' }, tile('landmark', on),
        h('div', { class: 'wp-main' }, h('h2', null, o.name), h('p', { class: 'wp-sub' }, meta)), h('div', { class: 'wp-acts' }, use, edit)),
      on ? groupsOf(ctx, o) : null);
  });
  const empty = a.items.length ? null : h('div', { class: 'wp-empty' }, h('p', null, 'Add your first organization. It is kept only in this browser, and you can delete it at any time.'));
  const body = h('div', { class: 'wp-page' },
    workplaceDash(ctx, (activeOrg() || {}).id, (activeOrg() || {}).name, !!activeOrg() && activeOrg().name === DEMO_ORG.name), h('h2', { class: 'wk-h' }, 'Organizations'), empty, ...cards, add, hasDemoOrg() ? null : demo);
  return { body, hideFoot: true, eyebrow: 'Workplace', meta: { title: 'Workplace', lead: '', hidden: true } };
}

// Settings (the gear) can change or delete the setup too.
export const hasSetup = () => !!activeOrg();
export const activeOrgInfo = () => { const o = activeOrg(); return o ? { id: o.id, name: o.name } : { id: '', name: 'Organization' }; };
export function deleteSetup() { const o = activeOrg(); if (o) wipe(o.id); S.homeTemp = null; W = null; }

// ---- the Home page: what this visit's analysis shows, from the result in memory (nothing is kept) ---------------------------------------------------------------------------------------
const GROUPS = [{ key: 'low', label: 'Low', levels: [1, 2], lv: 1 }, { key: 'mid', label: 'Mid', levels: [3], lv: 3 }, { key: 'high', label: 'High', levels: [4, 5], lv: 5 }];
const fmtDay = (s) => { const d = new Date(String(s || '').replace(' ', 'T')); return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }); };
function tileBox(label, ...kids) { return h('div', { class: 'hm-tile' }, h('p', { class: 'hm-l' }, label), ...kids); }

function homeTiles(R, ctx, runs = 1, demo = false) {
  const sm = R.summary || {}, flags = Array.isArray(R.flags) ? R.flags : [], pats = Array.isArray(R.patterns) ? R.patterns : [], tl = Array.isArray(R.timeline) ? R.timeline : [], tracks = (Array.isArray(R.tracks) ? R.tracks : []).filter((t) => t.key !== 'moral');          // Moral disengagement is not shown among the trends
  const n = Number(sm.messages_in_scope) || 0;
  const from = fmtDay(sm.period && sm.period.from), to = fmtDay(sm.period && sm.period.to);
  const latest = tileBox(demo ? 'Demo analysis' : 'Latest analysis', h('p', { class: 'hm-big' }, n.toLocaleString('en-US'), h('span', null, n === 1 ? ' message' : ' messages')),
    h('p', { class: 'hm-sub' }, [from && to ? (from === to ? from : `${from} to ${to}`) : '', sm.engine_used && sm.engine_used.key && sm.engine_used.key !== 'rules' ? 'Read with an AI engine' : 'Read with word rules'].filter(Boolean).join(' · ')));
  const counts = GROUPS.map((g) => flags.filter((f) => g.levels.includes(Number(f.risk && f.risk.level))).length), total = counts.reduce((x, y) => x + y, 0);
  const bar = h('div', { class: 'hm-bar', 'aria-hidden': 'true' }, GROUPS.map((g, i) => { const s = h('span', { class: `lvbg-${g.lv}` }); s.style.setProperty('flex-grow', String(counts[i] || 0)); s.style.setProperty('display', counts[i] ? 'block' : 'none'); return s; }));
  const strength = tileBox('Flags by strength', h('p', { class: 'hm-big' }, String(total), h('span', null, total === 1 ? ' flag' : ' flags')), total ? bar : null,
    h('p', { class: 'hm-key' }, GROUPS.map((g, i) => h('span', null, `${g.label} ${counts[i]}`))));
  const runsTile = demo
    ? tileBox('About this demo', h('p', { class: 'hm-big' }, n.toLocaleString('en-US'), h('span', null, ' messages')), h('p', { class: 'hm-sub' }, 'A made-up chat of 20 people. PTB made these numbers from it.'))
    : tileBox('Analyses this visit', h('p', { class: 'hm-big' }, String(runs), h('span', null, runs === 1 ? ' run' : ' runs')), h('p', { class: 'hm-sub' }, 'Open results shows the latest.'));
  // Tracks: one row for each track that was picked: how many messages carry its wording, which way it moved, and its bars along the chat
  const trackRows = tracks.map((t) => {
    const series = Array.isArray(t.series) ? t.series : [], top = Math.max(1, ...series.map((x) => Number(x.hits) || 0));
    const bars = h('span', { class: 'hm-spark', 'aria-hidden': 'true' }, series.map((x) => { const e = h('i'); e.style.setProperty('--h', String(x.hits ? Math.max(18, Math.round((Number(x.hits) / top) * 100)) : 6)); if (x.hits) e.classList.add('on'); return e; }));
    return h('li', { class: 'hm-trk', 'data-key': t.key, 'data-dir': trackDirKey(t) }, h('span', { class: 'hm-trk-name' }, t.name), bars, h('span', { class: 'hm-trk-n' }, `${Number(t.hits) || 0}`), h('span', { class: `hm-trk-dir ${trackDirKey(t)}` }, trackDirLabel(t)));
  });
  const tracksTile = tileBox('Trends along the chat', tracks.length ? h('ul', { class: 'hm-trks' }, trackRows) : h('p', { class: 'hm-sub' }, 'No trend was picked for this analysis.'),
    tracks.length ? h('div', { class: 'hm-tracks-foot' }, h('p', { class: 'hm-sub' }, 'Messages with each wording, and which way it moved.'), tracks.some((x) => x.key === 'escalation') && !demo ? h('button', { class: 'btn', type: 'button', 'data-open-escalation': '', on: { click: () => ctx.go('escalation') } }, icon('flame'), 'Escalation over time') : null) : h('button', { class: 'btn btn-sm', type: 'button', on: { click: () => ctx.go('focus') } }, icon('target'), 'Pick tracks'));
  // Kinds of behaviour: the families of the flags
  const fam = new Map();
  for (const f of flags) { const k = f.behaviour && f.behaviour.family_name; if (k) fam.set(k, (fam.get(k) || 0) + 1); }
  const kinds = [...fam].sort((x, y) => y[1] - x[1]).slice(0, 5), kmax = Math.max(1, ...kinds.map((x) => x[1]));
  const kindsTile = tileBox('Kinds of behaviour', kinds.length ? h('ul', { class: 'hm-kinds' }, kinds.map(([name, c]) => { const i = h('i'); i.style.setProperty('--w', String(Math.round((c / kmax) * 100))); return h('li', null, h('span', { class: 'hm-kind-name' }, name), h('span', { class: 'hm-kind-bar', 'aria-hidden': 'true' }, i), h('span', { class: 'hm-v' }, String(c))); })) : h('p', { class: 'hm-sub' }, 'No flags to group.'));
  const top = [...pats].sort((x, y) => (Number(y.strength) || 0) - (Number(x.strength) || 0)).slice(0, 5);
  const patterns = tileBox('Top patterns', top.length ? h('ul', { class: 'hm-rows' }, top.map((p) => h('li', null, h('span', null, p.name), h('span', { class: 'hm-v' }, STRENGTH_NAMES[Math.max(1, Math.min(5, Number(p.strength) || 1)) - 1])))) : h('p', { class: 'hm-sub' }, 'No patterns in this analysis.'));
  const max = Math.max(0, ...tl.map((b) => Number(b.count) || 0)), peak = max ? tl.find((b) => (Number(b.count) || 0) === max) : null;
  const bars = tl.length && max ? h('div', { class: 'hm-bars', role: 'img', 'aria-label': `Flags along the chat. Most flags: messages ${peak.from_n === peak.to_n ? peak.from_n : `${peak.from_n} to ${peak.to_n}`}.` }, tl.map((b) => { const e = h('i', { class: `lvbg-${Math.max(1, Number(b.max_level) || 1)}${b === peak ? ' peak' : ''}` }); e.style.setProperty('--h', String(Math.max(6, Math.round(((Number(b.count) || 0) / max) * 100)))); if (!b.count) e.style.setProperty('visibility', 'hidden'); return e; })) : null;
  const clusters = tileBox('Where it clusters', bars || h('p', { class: 'hm-sub' }, 'No flags to place along the chat.'),
    bars ? h('p', { class: 'hm-key' }, h('span', null, 'Message 1'), h('span', null, `Most flags: ${peak.from_n === peak.to_n ? `message ${peak.from_n}` : `messages ${peak.from_n} to ${peak.to_n}`}`), h('span', null, `Message ${tl[tl.length - 1].to_n}`)) : null);
  const SF = !demo && R.safety && R.safety.summary ? R.safety : null;
  const safetyTile = SF ? tileBox('High Risk', h('p', { class: 'hm-big' }, String(SF.summary.held || 0), h('span', null, SF.summary.held === 1 ? ' match held' : ' matches held')),
    h('p', { class: 'hm-sub' }, 'A person looks at each one. None is an alert.'), h('div', { class: 'hm-tracks-foot' }, h('button', { class: 'btn', type: 'button', 'data-open-safety': '', on: { click: () => ctx.go('safety') } }, icon('shield'), 'Open High Risk'))) : null;
  const foot = demo
    ? h('div', { class: 'hm-foot' }, h('button', { class: 'btn btn-primary', type: 'button', 'data-demo': 'run', disabled: !!S.running, on: { click: () => ctx.runDemo() } }, icon('play'), S.running ? 'Reading the demo chat' : 'Run the demo chat'), h('button', { class: 'btn', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'), h('span', { class: 'muted small' }, 'This is a preview. Run the chat to open the full results.'))
    : h('div', { class: 'hm-foot' }, h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('results') } }, icon('eye'), 'Open results'));
  return h('div', { class: 'hm-grid' }, h('div', { class: 'hm-row3' }, latest, strength, runsTile), h('div', { class: 'hm-row2' }, tracksTile, kindsTile), safetyTile ? h('div', { class: 'hm-row3' }, patterns, clusters, safetyTile) : h('div', { class: 'hm-row2' }, patterns, clusters), foot);
}

// What this visit has read for each organization, in memory only: the result that was current when the run arrived, under the organization that was active then.
// It goes with the chat: a new or deleted upload empties it. Nothing of it is written anywhere.
export function noteRun() {
  const R = S.result; if (!R || R.demo) return;
  noteRecord((activeOrg() || {}).id);
  if (S.orgRunsUp !== S.upload) { S.orgRuns = {}; S.orgRunsUp = S.upload; }
  const key = (activeOrg() || {}).id || '_', runs = S.orgRuns = S.orgRuns || {};
  const e = runs[key] || (runs[key] = { ids: [], result: null }), id = S.jobId || 'run';
  if (!e.ids.includes(id)) e.ids.push(id);
  e.result = R;
}
const runOf = (key) => { const e = S.result && S.orgRunsUp === S.upload && S.orgRuns && S.orgRuns[key]; return e || null; };

function banner(ctx, a) {
  const o = a.items.find((x) => x.id === a.active) || null;
  if (!o) return h('button', { class: 'hm-org', type: 'button', on: { click: () => ctx.go('workplace') } }, icon('plus'), h('span', { class: 'hm-org-name' }, 'Set up your organization'), h('span', { class: 'hm-org-go' }, 'Workplace', icon('chevron')));
  const menu = h('div', { class: 'hm-menu', id: 'hm-menu', hidden: true });
  const btn = h('button', { class: 'btn btn-sm hm-change', type: 'button', 'aria-expanded': 'false', 'aria-controls': 'hm-menu' }, 'Change', icon('chevron'));
  const close = (back) => { menu.hidden = true; btn.setAttribute('aria-expanded', 'false'); if (back) btn.focus(); };
  const items = a.items.map((x) => h('button', { class: 'hm-mi', type: 'button', 'aria-current': x.id === a.active ? 'true' : null, on: { click: () => { setActive(x.id); ctx.go('home'); announce(`${x.name} is now the active organization.`); } } },
    h('span', { class: 'wp-ico', 'aria-hidden': 'true' }, icon(x.purpose === 'community' ? 'message' : 'landmark')),
    h('span', { class: 'wp-main' }, h('span', { class: 'wp-name' }, x.name), h('span', { class: 'wp-sub' }, `${(PURPOSES.find((p) => p.key === x.purpose) || PURPOSES[0]).label}${x.groups.length ? ` · ${x.groups.length} ${x.groups.length === 1 ? 'group' : 'groups'}` : ''}`)),
    x.id === a.active ? h('span', { class: 'hm-tick', 'aria-label': 'Selected' }, icon('check')) : null));
  const add = h('button', { class: 'hm-mi hm-mi-add', type: 'button', on: { click: () => { openAddOrganization(); ctx.go('workplace'); } } }, h('span', { class: 'wp-plus', 'aria-hidden': 'true' }, icon('plus')), 'Add organization');
  mount(menu, items, add);
  btn.addEventListener('click', () => { const open = menu.hidden; menu.hidden = !open; btn.setAttribute('aria-expanded', String(open)); if (open) menu.querySelector('button')?.focus(); });
  const box = h('div', { class: 'hm-banner' }, h('div', { class: 'hm-bhead' }, tile('landmark', true),
    h('div', { class: 'wp-main' }, h('p', { class: 'hm-bname' }, o.name), h('p', { class: 'wp-sub' }, [o.kind, o.size].filter(Boolean).join(' · '))), btn), menu);
  box.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !menu.hidden) { e.stopPropagation(); close(true); } });
  document.addEventListener('pointerdown', (e) => { if (!menu.hidden && !box.contains(e.target)) close(false); }, true);
  return box;
}


export function viewHome(ctx) {
  if (S.result && !(S.orgRuns && S.orgRunsUp === S.upload && Object.values(S.orgRuns).some((x) => x.result === S.result))) noteRun();          // a result that arrived by another way belongs to the active organization
  const a = orgsNow(), o = a.items.find((x) => x.id === a.active) || null, e = runOf(o ? o.id : '_');
  const isDemo = !!o && o.name === DEMO_ORG.name;
  let main;
  if (e) main = [homeTiles(e.result, ctx, e.ids.length)];
  else if (isDemo || !hasRealRuns()) {          // no real analysis yet: the example from the demo chat stands in, and goes away with the first real one
    const slot = h('div', { class: 'hm-slot' }, h('p', { class: 'muted' }, 'Loading the demo analysis.'));
    loadDemoResult().then((R) => { if (slot.isConnected) mount(slot, h('p', { class: 'hm-sub hm-example' }, 'Example data from a made-up chat. It goes away after your first analysis.'), homeTiles(R, ctx, 0, true)); }).catch(() => { if (slot.isConnected) mount(slot, h('div', { class: 'hm-empty' }, h('h2', null, 'Start the first analysis for Sentinel Cyber Group (demo)'), h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))); });
    main = [slot];
  } else main = [h('div', { class: 'hm-empty' }, h('h2', null, o ? `Start the first analysis for ${o.name}` : 'Start your first analysis'),
    h('p', { class: 'muted' }, o ? 'Nothing has been read for this organization in this visit. Results are not kept after you close the page.' : 'No analysis in this visit yet. Results are not kept after you close the page.'),
    h('button', { class: 'btn btn-primary', type: 'button', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'))];
  return { body: h('div', { class: 'hm-page' }, banner(ctx, a), ...main), hideFoot: true, eyebrow: 'Home', meta: { title: 'Home', lead: '', hidden: true } };
}
