const NS = 'http://www.w3.org/2000/svg';
const $ = id => document.getElementById(id);
const fmt = n => n.toLocaleString();
const short = n => n >= 1e6 ? (n / 1e6).toFixed(1) + 'M' : n >= 1e3 ? Math.round(n / 1e3) + 'K' : String(n);
const usd = n => '$' + n.toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});

function h(tag, attrs, ...kids) {
  const svg = ['svg', 'path', 'circle', 'rect', 'title', 'g', 'text'].includes(tag);
  const el = svg ? document.createElementNS(NS, tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') el.setAttribute('class', v);
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null) el.append(c.nodeType ? c : document.createTextNode(String(c)));
  return el;
}
const READER = {hermit_engine: 'Ollama', claude_login: 'Claude login', anthropic_api: 'Claude (paid)', openai_api: 'OpenAI (paid)', word_rules: 'Word rules'};
const clear = el => { while (el.firstChild) el.removeChild(el.firstChild); return el; };

async function api(url) {
  const r = await fetch(url, {credentials: 'same-origin'});
  if (r.status === 401) { location.href = 'login.html'; throw new Error('signed out'); }
  if (!r.ok) throw new Error('Could not load');
  return r.json();
}
const fail = (el, m) => clear(el).append(h('p', {class: 'error', role: 'alert'}, m));

let ME = null, SHOW_ARCH = false;
const ICON_P = {edit: 'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4', box: 'M3 5h18v4H3zM5 9v10h14V9M10 13h4', trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6'};
const ricon = d => { const s = h('svg', {viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.9', 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true'}, h('path', {d})); return s; };
async function rpost(path, body) {
  const r = await fetch(path, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const j = await r.json().catch(() => ({})); if (r.status === 401) { location.href = 'login.html'; throw new Error('signed out'); }
  if (!r.ok) throw new Error(j.error || j.message || 'Could not do that'); return j;
}
function rowActions(o) {                                                    // edit, archive and remove: icons only, the name shows on hover; removing asks once in the same row
  const stop = fn => ev => { ev.preventDefault(); ev.stopPropagation(); fn(ev); };
  const b = (cls, title, icon, fn) => h('button', {type: 'button', class: 'rbtn ' + cls, title, 'aria-label': title + ' ' + o.name, onclick: stop(fn)}, ricon(icon));
  const box = h('span', {class: 'racts'});
  const idle = () => { clear(box).append(b('edit', 'Edit', ICON_P.edit, () => editDialog(o)), b(o.archived ? 'unarch on' : 'arch', o.archived ? 'Take out of the archive' : 'Archive', ICON_P.box, async () => { try { await rpost('api/license/admin/archive-org', {org_id: o.id, archive: !o.archived}); load(); } catch (e) { alert(e.message); } }), ...(o.owner_org ? [] : [b('del', 'Remove', ICON_P.trash, ask)])); };      // your own organizations (the ones your code opens) have no remove icon
  const ask = () => { const yes = h('button', {type: 'button', class: 'rconf yes', onclick: stop(async () => { yes.disabled = true; yes.textContent = 'Removing\u2026'; try { await rpost('api/license/admin/remove-org', {org_id: o.id, confirm_name: o.name}); window.dispatchEvent(new CustomEvent('felixa-org-removed', {detail: {id: o.id}})); load(); } catch (e) { yes.textContent = 'Could not remove'; setTimeout(idle, 2200); } })}, 'Remove'), no = h('button', {type: 'button', class: 'rconf', onclick: stop(idle)}, 'Cancel'); clear(box).append(yes, no); yes.focus(); setTimeout(() => { if (box.contains(yes) && !yes.disabled) idle(); }, 8000); };
  idle(); return box;
}
function archChip(n) {                                                      // "Archived 2": shows or hides the archived rows
  let c = $('showarch'); const bar = $('colsbar'); if (!bar) return;
  if (!c) { c = h('button', {type: 'button', class: 'ibtn', id: 'showarch', 'aria-pressed': 'false', onclick: () => { SHOW_ARCH = !SHOW_ARCH; load(); }}); bar.append(c); }
  c.hidden = !(n || SHOW_ARCH); c.textContent = 'Archived ' + (n || ''); c.setAttribute('aria-pressed', String(SHOW_ARCH));
}
function editDialog(o) {
  let d = $('org-edit'); if (d) d.remove();
  const person = !!o.personal, name = h('input', {type: 'text', maxlength: '80', value: o.name, 'aria-label': 'Name', autocomplete: 'off'}), mail = h('input', {type: 'email', maxlength: '200', value: o.contact_email || '', placeholder: 'E-mail', 'aria-label': 'E-mail', autocomplete: 'off'});
  const reg = h('select', {'aria-label': 'Region'}, h('option', {value: 'US'}, 'US'), h('option', {value: 'EU'}, 'EU')); reg.value = o.region;
  const msg = h('p', {class: 'msg', role: 'status', 'aria-live': 'polite'}), go = h('button', {type: 'submit', class: 'go'}, 'Save'), close = h('button', {type: 'button'}, 'Close');
  const form = h('form', {novalidate: 'novalidate'}, h('h2', {}, person ? 'Edit user' : 'Edit organization'), name, mail, ...(person ? [] : [reg]), h('div', {class: 'row'}, close, go), msg);
  d = h('dialog', {class: 'hsm-dlg', id: 'org-edit'}, form); document.body.append(d); close.onclick = () => d.close(); d.addEventListener('close', () => d.remove());
  form.addEventListener('submit', async ev => { ev.preventDefault(); go.disabled = true; msg.textContent = '';
    try { const body = {org_id: o.id, name: name.value, contact_email: mail.value}; if (!person) body.region = reg.value; await rpost('api/license/admin/edit-org', body); d.close(); load(); }
    catch (e) { msg.className = 'msg err'; msg.textContent = e.message; go.disabled = false; } });
  d.showModal(); name.focus(); name.select();
}
const roleOf = org => ME.is_owner ? 'owner' : ((ME.orgs.find(o => o.id === org) || {}).role || 'viewer');
const canEdit = org => ['owner', 'admin'].includes(roleOf(org));

async function load() {
  try {
    const me0 = await api('api/me');
    if (me0.teacher && !me0.is_owner && !(me0.orgs || []).length) { location.href = 'teach.html'; return; }   // a teacher without customer access goes straight to Teach
    const [me, d] = await Promise.all([Promise.resolve(me0), api('api/overview')]); ME = me;
    $('who').textContent = me.email + (me.is_owner ? ' · Platform owner' : ''); $('demo').hidden = !d.demo;
    if ($('teachlink')) $('teachlink').hidden = !me.teacher;
    if ($('licenceslink')) $('licenceslink').hidden = !me.license;
    if ($('docslink')) $('docslink').hidden = !me.is_owner;
    $('h1').textContent = me.is_owner ? 'All organizations' : 'Your organization';
    $('thSetup').hidden = !me.is_owner; $('thTok').hidden = $('thCost').hidden = $('thRdr').hidden = $('thApp').hidden = !me.is_owner;
    const owner = me.is_owner, all = d.organizations, kept = all.filter(o => !o.removed), shown = kept.filter(o => SHOW_ARCH || !o.archived), nArch = kept.filter(o => o.archived).length;
    d.organizations = shown;
    const t = {...d.totals, organizations: shown.length, workplaces: shown.reduce((a, o) => a + o.workplaces, 0), people: shown.reduce((a, o) => a + o.people, 0)};
    clear($('totals')).append(...[['Organizations', fmt(t.organizations)], ['Workplaces', fmt(t.workplaces)], ['People', fmt(t.people)],
      ['Flags this week', fmt(t.flags_week)], ...(t.tokens === undefined ? [] : [['Tokens, 30 days', short(t.tokens)], ['Cost, 30 days', usd(t.cost), t.prices_confirmed ? '' : 'Estimated']])]
      .map(([l, v, tag]) => h('div', {class: 'tot'}, h('b', {}, v), h('span', {}, l), tag ? h('em', {class: 'tag'}, tag) : null)));
    $('empty').hidden = d.organizations.length > 0;
    clear($('orgs')).append(...d.organizations.map(o => {
      const tr = h('tr', {tabindex: 0, role: 'button', 'aria-label': (owner && o.personal ? 'Open ' : 'Show workplaces of ') + o.name, 'data-id': o.id, 'data-kind': o.personal ? 'personal' : 'org'},
        h('td', {}, owner ? h('div', {class: 'nrow'}, h('span', {class: 'nm'}, o.name), rowActions(o)) : o.name), h('td', {class: 'apps'}, ...(o.apps || []).map(a => h('span', {class: 'apill'}, a))), h('td', {}, o.region), h('td', {}, o.plan), h('td', {}, h('span', {class: 'st ' + (o.state || o.status), title: o.trial_end ? 'Trial ends ' + new Date(o.trial_end * 1000).toLocaleDateString() : ''}, o.state || o.status)),
        ...(me.is_owner ? [h('td', {title: o.setup && o.setup.next ? 'Next: ' + o.setup.next : 'All steps done'}, o.setup ? h('span', {class: 'pill' + (o.setup.done === o.setup.total ? '' : ' warn')}, o.setup.done + '/' + o.setup.total) : '–')] : []),
        h('td', {class: 'n'}, o.workplaces), h('td', {class: 'n'}, fmt(o.people)), ...(me.is_owner ? [h('td', {class: 'n'}, short(o.tokens)), h('td', {class: 'n'}, usd(o.cost)), h('td', {}, READER[o.reader] || o.reader || '–'), h('td', {}, o.app_version ? 'v' + o.app_version : '–')] : []), h('td', {}, o.last_active));
      if (o.archived) tr.classList.add('archived');
      const go = () => owner && o.personal ? (location.href = 'organization.html?org=' + encodeURIComponent(o.id)) : showOrg(tr, o.id);      // a user has no workplaces or people to show: the row opens the user's own folder
      tr.addEventListener('click', go); tr.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
      return tr;
    }));
    archChip(nArch);
    document.dispatchEvent(new Event('orgs-rendered'));                              // the owner's Master adds the monthly fee columns
    if (!me.is_owner && d.organizations.length === 1) showOrg($('orgs').firstChild, d.organizations[0].id);
  } catch (e) { if (e.message !== 'signed out') fail($('totals'), 'Could not load the dashboard. Reload the page.'); }
}

let curRow = null, curOrg = null;
function openPanel(title, back) {
  $('panel').hidden = false; $('cols').classList.add('open'); $('ptitle').textContent = title; $('back').hidden = !back;
}
function closePanel() {
  $('panel').hidden = true; $('cols').classList.remove('open', 'wide'); $('wide').setAttribute('aria-pressed', 'false');
  document.querySelectorAll('#orgs tr').forEach(r => r.classList.remove('sel')); if (curRow) curRow.focus(); curRow = null;
}
function toggleWide() {
  const on = $('cols').classList.toggle('wide'); $('wide').setAttribute('aria-pressed', String(on)); $('wide').setAttribute('aria-label', on ? 'Shrink' : 'Expand'); $('wide').title = on ? 'Shrink' : 'Expand';
}

async function showOrg(row, id) {
  curRow = row; curOrg = id;
  document.querySelectorAll('#orgs tr').forEach(r => r.classList.remove('sel')); row.classList.add('sel');
  try {
    const d = await api(`api/orgs/${id}/workplaces`);
    openPanel(d.organization, false);
    clear($('pbody')).append(
      ...d.workplaces.map(w => {
        const card = h('div', {class: 'wp', tabindex: 0, role: 'button', 'aria-label': 'Show results of ' + w.name}, h('b', {}, w.name),
          h('small', {}, `${fmt(w.people)} people · ${fmt(w.chats_week)} chats this week · ${w.flags_week} flags${w.tokens === undefined ? '' : ` · ${short(w.tokens)} tokens · ${usd(w.cost)}`} · ${w.status} · last active ${w.last_active}${w.reader ? ' · ' + (READER[w.reader] || w.reader) : ''}${w.app_version ? ' · v' + w.app_version : ''}`));
        const go = () => showResults(id, w.id);
        card.addEventListener('click', go); card.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
        return card;
      }), ...(d.workplaces.length ? [] : [h('p', {class: 'empty'}, 'No workplaces yet.')]), ...(canEdit(id) ? orgActions(id) : []));
  } catch (e) { if (e.message !== 'signed out') { openPanel('Workplaces', false); fail(clear($('pbody')), 'Could not load workplaces.'); } }
}

function field(label, el) { return h('label', {class: 'f'}, label, el); }
function peopleSection(id, post, msg) {
  const box = h('div', {class: 'people'});
  const reload = async () => {
    try {
      const d = await api(`api/orgs/${id}/members`);
      const act = async (path, body, okText) => { try { const r = await post(`api/orgs/${id}/${path}`, body); if (r.link) { msg.textContent = 'Send this link to the person. It works once and expires in 24 hours: ' + new URL('.' + r.link, location.href).href; } else if (okText) msg.textContent = okText; reload(); } catch (e) { msg.textContent = e.message; } };
      clear(box).append(h('h4', {}, 'People'),
        ...d.members.map(m => {
          const me = m.email === ME.email, sel = h('select', {'aria-label': 'Role of ' + m.email}, h('option', {value: 'viewer'}, 'Viewer'), h('option', {value: 'admin'}, 'Admin'));
          sel.value = m.role; sel.addEventListener('change', () => act('members/role', {email: m.email, role: sel.value}));
          return h('div', {class: 'person'}, h('span', {class: 'em'}, m.email + (me ? ' (you)' : '')), sel,
            h('button', {class: 'ibtn', title: 'New password and authenticator key', onclick: () => act('members/reset', {email: m.email})}, 'Reset sign-in'),
            h('button', {class: 'ibtn', onclick: () => { if (confirm('Remove ' + m.email + ' from this organization?')) act('members/remove', {email: m.email}, 'Removed.'); }}, 'Remove'));
        }),
        ...d.pending.map(m => h('div', {class: 'person'}, h('span', {class: 'em'}, m.email + ' · invited as ' + m.role), h('button', {class: 'ibtn', onclick: () => act('invites/revoke', {email: m.email}, 'Invitation cancelled.')}, 'Cancel invitation'))));
    } catch (e) { clear(box).append(h('p', {class: 'error'}, 'Could not load people.')); }
  };
  reload(); box.reload = reload; return box;
}

const SRC = {youtube: ['YouTube', 'API key'], twitch: ['Twitch', 'client id:secret'], reddit: ['Reddit', 'client id:secret']};
function sourcesSection(id, post, msg) {
  const box = h('div', {class: 'people'});
  const reload = async () => {
    try {
      const d = await api(`api/orgs/${id}/sources`);
      clear(box).append(h('h4', {}, 'Sources for Environment Setup' + (d.enabled ? '' : ' (not turned on)')), ...d.sources.map(x => {
        const inp = h('input', {type: 'password', autocomplete: 'off', placeholder: SRC[x.source][1], 'aria-label': SRC[x.source][0] + ' key', maxlength: 300});
        const go = async body => { try { await post(`api/orgs/${id}/sources`, body); msg.textContent = body.remove ? 'Removed.' : 'Connected.'; reload(); } catch (e) { msg.textContent = e.message; } };
        return h('div', {class: 'person'}, h('span', {class: 'em'}, SRC[x.source][0] + (x.connected ? ' · connected' : ' · not connected')), inp,
          h('button', {class: 'ibtn', onclick: () => { if (!inp.value.trim()) { msg.textContent = 'Paste the key first.'; return; } go({source: x.source, secret: inp.value.trim()}); }}, x.connected ? 'Replace' : 'Connect'),
          ...(x.connected ? [h('button', {class: 'ibtn', onclick: () => { if (confirm('Remove the ' + SRC[x.source][0] + ' connection?')) go({source: x.source, remove: true}); }}, 'Remove')] : []));
      }));
    } catch (e) { clear(box).append(h('p', {class: 'error'}, 'Could not load sources.')); }
  };
  reload(); return box;
}

const iso = ts => ts ? new Date(ts * 1000).toISOString().slice(0, 10) : '';
function limitsSection(id, post, msg) {
  const box = h('div', {class: 'people'});
  const load = async () => {
    try {
      const d = await api('api/overview'), o = d.organizations.find(x => x.id === id); if (!o) return;
      const st = h('select', {'aria-label': 'Status'}, ...['Trial', 'Active', 'Paused'].map(x => h('option', {value: x}, x))); st.value = o.status;
      const te = h('input', {type: 'date', 'aria-label': 'Trial ends', value: iso(o.trial_end)});
      const cap = h('input', {type: 'number', min: 0, step: 1, 'aria-label': 'Monthly cost cap in dollars, 0 for none', value: Math.round((o.cap_cents || 0) / 100)});
      const sh = h('input', {type: 'checkbox', 'aria-label': 'Teaching data allowed'}); sh.checked = !!o.share_teaching;
      clear(box).append(h('h4', {}, 'Plan and limits' + (o.state && o.state !== o.status ? ' (' + o.state + ')' : '')),
        h('div', {class: 'row'}, st, h('span', {class: 'note'}, 'Trial ends'), te, h('span', {class: 'note'}, 'Cap $/month'), cap),
        h('div', {class: 'row'}, h('label', {class: 'row'}, sh, h('span', {}, 'Masked examples may be kept for teaching')),
          h('button', {class: 'ibtn pri', onclick: async () => {
            if (!confirm('Save the plan and limits for ' + o.name + '? Paused takes effect on the next request.')) return;
            const body = {status: st.value, trial_end: te.value ? Math.floor(new Date(te.value + 'T23:59:59Z').getTime() / 1000) : null, cap_cents: Math.round((parseFloat(cap.value) || 0) * 100), share_teaching: sh.checked};
            try { await post(`api/orgs/${id}/limits`, body); msg.textContent = 'Saved.'; load(); } catch (e) { msg.textContent = e.message; } }}, 'Save')));
    } catch (e) { clear(box).append(h('p', {class: 'error'}, 'Could not load the limits.')); }
  };
  load(); return box;
}

function onboardingSection(id) {
  const box = h('div', {class: 'people'});
  (async () => { try {
    const d = await api(`api/orgs/${id}/onboarding`);
    clear(box).append(h('h4', {}, `Getting started, ${d.done} of ${d.total}`), ...d.steps.map(x => h('div', {class: 'person'},
      h('span', {class: 'dot ' + (x.done ? 'ok' : x.next ? 'warn' : '')}), h('span', {class: 'em'}, x.label), h('span', {class: 'note'}, x.done ? 'Done' : x.next ? x.hint : ''))),
      ...(ME.is_owner && d.mail && d.next ? [h('div', {class: 'row'}, h('button', {class: 'ibtn', onclick: async () => {
        if (!confirm('E-mail the admins of this organization the next step?')) return; const out = box.querySelector('.rem');
        try { const r = await fetch(`api/orgs/${id}/remind`, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}', credentials: 'same-origin'}); const j = await r.json().catch(() => ({})); out.textContent = r.ok ? `Sent to ${j.sent} of ${j.of} admins.` : (j.error || 'Could not send.'); } catch (e) { out.textContent = 'Could not send.'; } }}, 'Send reminder'), h('span', {class: 'muted rem', role: 'status'}, ''))] : []));
  } catch (e) { clear(box).append(h('p', {class: 'error'}, 'Could not load the checklist.')); } })();
  return box;
}

function appAccessSection(id, post, msg) {
  const box = h('div', {class: 'people'});
  const load = async () => {
    try {
      const d = await api(`api/orgs/${id}/appaccess`);
      const code = h('input', {type: 'text', readonly: true, value: d.code, 'aria-label': 'App access code'});
      const link = d.url ? h('a', {href: d.url, target: '_blank', rel: 'noopener'}, d.url.replace(/^https:\/\//, '')) : h('span', {class: 'muted'}, 'Set HERMIT_APP_URL to show the address here');
      const test = ME.is_owner ? h('div', {class: 'row'}, h('span', {class: 'note'}, 'Testing'), h('label', {class: 'note'}, h('input', {type: 'checkbox', checked: !!d.testing, onchange: async ev => { try { await post(`api/orgs/${id}/appaccess`, {action: 'testing', on: ev.target.checked}); msg.textContent = ev.target.checked ? 'Testing on: this organization can pick the Claude login and the OpenAI login in the app.' : 'Testing off.'; } catch (e) { msg.textContent = e.message; ev.target.checked = !ev.target.checked; } }}), ' Testers may pick the Claude login and the OpenAI login in the app')) : null;
      clear(box).append(h('h4', {}, 'App access' + (d.enabled ? '' : ' (not set up on this server)')), ...(test ? [test] : []),
        h('div', {class: 'row'}, h('span', {class: 'note'}, 'Address'), link),
        h('div', {class: 'row'}, h('span', {class: 'note'}, 'Code'), code,
          h('button', {class: 'ibtn', onclick: async () => { try { await navigator.clipboard.writeText(d.code); msg.textContent = 'Code copied.'; } catch (e) { code.select(); msg.textContent = 'Press Copy on your keyboard.'; } }}, 'Copy'),
          h('button', {class: 'ibtn', onclick: async () => { if (!confirm('Make a new code? Everyone using the old code is signed out of the app.')) return;
            try { await post(`api/orgs/${id}/appaccess`, {action: 'new'}); msg.textContent = 'New code made.'; load(); } catch (e) { msg.textContent = e.message; } }}, 'New code')));
    } catch (e) { clear(box).append(h('p', {class: 'error'}, 'Could not load the app access.')); }
  };
  load(); return box;
}

function orgActions(id) {
  const msg = h('p', {class: 'muted', role: 'status'}, '');
  const wn = h('input', {type: 'text', maxlength: 80, placeholder: 'New workplace name'});
  const em = h('input', {type: 'email', placeholder: 'person@company.com', autocomplete: 'off'});
  const rl = h('select', {}, h('option', {value: 'viewer'}, 'Viewer'), h('option', {value: 'admin'}, 'Admin'));
  const link = h('input', {readonly: true, hidden: true, 'aria-label': 'Invitation link'});
  const post = async (path, body) => { const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'}); const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'Something went wrong'); return d; };
  const people = peopleSection(id, post, msg);
  return [h('div', {class: 'actions'}, h('h4', {}, 'Add a workplace'),
      h('div', {class: 'row'}, wn, h('button', {class: 'ibtn', onclick: async () => { try { await post(`api/orgs/${id}/workplaces`, {name: wn.value}); showOrg(curRow, id); } catch (e) { msg.textContent = e.message; } }}, 'Add')),
    h('h4', {}, 'Invite a person'),
      h('div', {class: 'row'}, em, rl, h('button', {class: 'ibtn', onclick: async () => { try { const d = await post(`api/orgs/${id}/invites`, {email: em.value, role: rl.value});
        if (d.added) { msg.textContent = 'That person already has an account and now has access.'; link.hidden = true; } else { link.value = new URL('.' + d.link, location.href).href; link.hidden = false; link.select(); msg.textContent = d.emailed ? 'Invitation e-mailed. The link below also works once and expires in 3 days.' : 'Send this link to the person. It works once and expires in 3 days.'; people.reload(); } } catch (e) { msg.textContent = e.message; } }}, 'Invite')),
      link, msg, onboardingSection(id), appAccessSection(id, post, msg), ...(ME.is_owner ? [limitsSection(id, post, msg)] : []), people, sourcesSection(id, post, msg))];
}

function chatForm(org, wid) {
  const file = h('input', {type: 'file', 'aria-label': 'Chat file'}), msg = h('p', {class: 'muted', role: 'status'}, ''), btn = h('button', {class: 'ibtn'}, 'Read chat');
  btn.addEventListener('click', async () => {
    const f = file.files[0]; if (!f) { msg.textContent = 'Choose a chat file first.'; return; }
    btn.disabled = true; msg.textContent = 'Reading… this can take a minute.';
    try {
      const r = await fetch(`api/orgs/${org}/workplaces/${wid}/chats`, {method: 'POST', headers: {'Content-Type': 'application/octet-stream', 'X-Filename': f.name}, body: f, credentials: 'same-origin'});
      const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'Something went wrong');
      for (;;) {
        await new Promise(res => setTimeout(res, 2000));
        const j = await api('api/chats/' + d.job);
        if (j.state === 'done') { showResults(org, wid); return; }
        if (j.state === 'failed') throw new Error(j.error);
      }
    } catch (e) { msg.textContent = e.message; btn.disabled = false; }
  });
  return h('div', {class: 'actions'}, h('h4', {}, 'Add a chat'), h('div', {class: 'row'}, file, btn), msg);
}

async function showResults(org, wid) {
  const box = clear($('pbody'));
  try {
    const r = await api(`api/orgs/${org}/workplaces/${wid}/results`), u = r.usage;
    openPanel(r.workplace, true);
    const max = Math.max(1, ...r.weeks.map(w => w.chats)), lmax = Math.max(1, ...r.levels.map(l => l.count));
    const W = 280, bw = W / r.weeks.length;
    const bars = h('svg', {viewBox: `0 0 ${W} 100`, class: 'chart', role: 'img', 'aria-label': 'Chats per week'},
      ...r.weeks.map((w, i) => h('g', {}, h('rect', {x: i * bw + 3, y: 80 - 76 * w.chats / max, width: bw - 6, height: Math.max(1, 76 * w.chats / max), rx: 3, fill: '#E8930C'}, h('title', {}, `${w.label}: ${fmt(w.chats)} chats, ${w.flags} flags`)),
        h('text', {x: i * bw + bw / 2, y: 95, 'text-anchor': 'middle', 'font-size': 9, fill: '#667'}, w.label))));
    box.append(h('p', {class: 'crumb'}, r.organization),
      h('div', {class: 'rgrid'},
        h('div', {}, miniGrid([[fmt(r.people), 'people'], [fmt(r.chats_week), 'chats / week'], [fmt(r.flags_week), 'flags / week'], [r.flag_rate + '%', 'flag rate']]),
          h('h4', {}, 'Chats per week'), bars,
          h('h4', {}, 'Flags by level, 30 days'), ...r.levels.map(l => h('div', {class: 'lv'}, h('span', {}, l.level),
            h('svg', {viewBox: '0 0 100 10', preserveAspectRatio: 'none', class: 'lvbar', 'aria-hidden': 'true'}, h('rect', {width: 100 * l.count / lmax, height: 10, rx: 3, fill: '#FBC207'})), h('em', {}, l.count)))),
        h('div', {},
          h('h4', {}, 'Conflict and disagreement, 30 days'), miniGrid((r.behaviour || []).map(b => [fmt(b.count), b.label])),
          h('h4', {}, 'Usage, last 30 days'),
          miniGrid(u.tokens === undefined ? [[fmt(u.calls), 'calls']] : [[short(u.tokens), 'tokens total'], [`${short(u.tokens_in)} / ${short(u.tokens_out)}`, 'in / out'], [usd(u.cost) + (u.prices_confirmed ? '' : ' est.'), `total price (${u.currency})`], [fmt(u.calls), 'calls']]),
          usageView(u))),
      engineTable(u), ...(u.prices ? priceTable(u) : []), ...(canEdit(org) ? [chatForm(org, wid)] : []));
  } catch (e) { if (e.message !== 'signed out') box.append(h('p', {class: 'error', role: 'alert'}, 'Could not load results.')); }
}

$('close').addEventListener('click', closePanel);
$('wide').addEventListener('click', toggleWide);
$('back').addEventListener('click', () => { if (curRow) showOrg(curRow, curOrg); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && !$('panel').hidden) { if (!$('back').hidden) $('back').click(); else closePanel(); } });

const miniGrid = items => h('div', {class: 'mini'}, ...items.map(([b, s]) => h('div', {}, h('b', {}, b), s)));

function usageView(u) {
  const wrap = h('div', {}), view = h('div', {});
  let key = u.tokens > 0 ? 'tokens' : 'calls';
  if (u.tokens === undefined) { clear(view).append(pie(u.services, 'calls')); return view; }
  const bt = h('button', {class: key === 'tokens' ? 'on' : '', onclick: () => set('tokens')}, 'Tokens'), bc = h('button', {class: key === 'calls' ? 'on' : '', onclick: () => set('calls')}, 'Calls');
  function set(k) { key = k; bt.classList.toggle('on', k === 'tokens'); bc.classList.toggle('on', k === 'calls'); clear(view).append(pie(u.services, k)); }
  wrap.append(h('div', {class: 'seg'}, bt, bc), view); set(key); return wrap;
}

const COLORS = ['#C66B04', '#FBD509', '#3C7DD9', '#2E9E6B', '#C2553B', '#8A6FC9', '#888'];
function pie(rows, key) {
  const items = rows.filter(x => x[key] > 0), tot = items.reduce((a, x) => a + x[key], 0);
  if (!tot) return h('p', {class: 'empty'}, 'No usage yet.');
  let a0 = -Math.PI / 2;
  const P = (a, r) => [60 + r * Math.cos(a), 60 + r * Math.sin(a)].map(v => v.toFixed(2)).join(' ');
  const name = x => x.label + (x.model ? ' · ' + x.model : '');
  const slices = items.map((x, i) => {
    const f = x[key] / tot, a1 = a0 + f * 2 * Math.PI, c = COLORS[i % COLORS.length];
    const s = f >= .9999 ? h('circle', {cx: 60, cy: 60, r: 56, fill: c}, h('title', {}, name(x))) : h('path', {d: `M60 60 L${P(a0, 56)} A56 56 0 ${f > .5 ? 1 : 0} 1 ${P(a1, 56)} Z`, fill: c}, h('title', {}, `${name(x)}: ${fmt(x[key])}`));
    a0 = a1; return s;
  });
  return h('div', {class: 'piewrap'}, h('svg', {viewBox: '0 0 120 120', width: 120, height: 120, role: 'img', 'aria-label': 'Share by service'}, ...slices, h('circle', {cx: 60, cy: 60, r: 26, class: 'piehole', fill: '#fff'})),
    h('div', {}, ...items.map((x, i) => h('div', {class: 'lg'}, h('svg', {viewBox: '0 0 10 10', width: 10, height: 10}, h('rect', {width: 10, height: 10, rx: 2, fill: COLORS[i % COLORS.length]})), h('span', {}, name(x)), h('em', {}, (100 * x[key] / tot).toFixed(1) + '%')))));
}

function engineTable(u) {
  const own = u.tokens !== undefined;
  return h('table', {class: 'sv'}, h('thead', {}, h('tr', {}, h('th', {}, 'Service'), h('th', {}, 'Role'), ...(own ? [h('th', {}, 'Model')] : []), h('th', {class: 'n'}, 'Calls'), ...(own ? [h('th', {class: 'n'}, 'Tokens'), h('th', {class: 'n'}, 'Price')] : []))),
    h('tbody', {}, ...u.services.map(x => h('tr', {}, h('td', {}, x.label), h('td', {}, x.role), ...(own ? [h('td', {}, x.model || '–')] : []), h('td', {class: 'n'}, fmt(x.calls)),
      ...(own ? [h('td', {class: 'n'}, x.tokens ? short(x.tokens) : '–'), h('td', {class: 'n'}, x.model ? usd(x.cost) : '–')] : [])))));
}

function priceTable(u) {
  return [h('h4', {}, `Price per 1 million tokens (${u.currency})${u.prices_confirmed ? '' : ' · estimated'}`),
    h('table', {class: 'sv'}, h('thead', {}, h('tr', {}, h('th', {}, 'Model'), h('th', {class: 'n'}, 'In'), h('th', {class: 'n'}, 'Out'))),
      h('tbody', {}, ...Object.entries(u.prices).map(([m, p]) => h('tr', {}, h('td', {}, m), h('td', {class: 'n'}, usd(p.in)), h('td', {class: 'n'}, usd(p.out))))))];
}

$('out').addEventListener('click', async () => { await fetch('api/logout', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}', credentials: 'same-origin'}); location.href = 'login.html'; });
async function engine() {
  if (!ME || !ME.is_owner) return;
  try {
    const e = await api('api/engine'), el = $('eng'); el.hidden = false;
    el.className = 'eng ' + (e.engine === 'hermit_engine' ? 'ok' : e.connected ? 'warn' : 'down');
    el.textContent = e.engine === 'hermit_engine' ? 'Hermit engine connected (Ollama)' : e.engine === 'claude_login' ? 'Testing: Claude login' : e.engine === 'codex_login' ? 'Testing: OpenAI login' : e.engine === 'word_rules' ? 'Backup: word rules' : 'Engine not reachable';
    drawRuns(); $('readers').hidden = false; $('swHermit').checked = !(e.engines && e.engines.hermit === false); $('swPhantom').checked = !(e.engines && e.engines.phantom === false); $('swClaude').checked = !!(e.switches && e.switches.claude_login); $('swCodex').checked = !!(e.switches && e.switches.codex_login);
  } catch (e) {}
}
async function saveSwitches() {
  const m = $('swMsg'); m.textContent = '';
  try { const r = await fetch('api/engine/switches', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({hermit: $('swHermit').checked, phantom: $('swPhantom').checked, claude_login: $('swClaude').checked, codex_login: $('swCodex').checked}), credentials: 'same-origin'}); if (!r.ok) throw new Error('save'); m.textContent = 'Saved.'; engine(); }
  catch (e) { m.textContent = 'Could not save.'; }
}
async function drawRuns() {
  const box = $('swRuns');
  try { const r = await fetch('api/engine/runs', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}', credentials: 'same-origin'}), j = await r.json();
    if (!r.ok || !j.ok || !j.runs.length) { box.hidden = true; return; }
    const t = s => s < 90 ? s + ' s' : Math.round(s / 60) + ' min', names = {claude_cli: 'Claude login', codex_cli: 'OpenAI login', ollama: 'Hermit engine', anthropic: 'Claude', openai: 'OpenAI'};
    box.textContent = ''; const head = document.createElement('p'); head.className = 'note';
    head.textContent = 'Middle speed: ' + (j.seconds_per_message != null ? j.seconds_per_message + ' s per message' : 'not enough readings') + ' · typical reading ' + t(j.typical_seconds) + ' · last ' + j.runs.length + ' readings'; box.append(head);
    const tb = document.createElement('table'); tb.className = 'tbl'; const hr = tb.createTHead().insertRow();
    for (const h of ['When', 'Engine', 'Messages', 'Told', 'Took']) { const c = document.createElement('th'); c.textContent = h; if (h !== 'When' && h !== 'Engine') c.className = 'n'; hr.append(c); }
    const bd = tb.createTBody();
    for (const x of j.runs) { const row = bd.insertRow(); [new Date(x.at * 1000).toLocaleString([], {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'}), (names[x.engine] || x.engine) + (x.light ? '' : ' · full'), x.messages, t(x.told), t(x.took)].forEach((v, i) => { const c = row.insertCell(); c.textContent = v; if (i > 1) c.className = 'n'; }); }
    box.append(tb); box.hidden = false; } catch (e) { box.hidden = true; } }
$('swSpeed').addEventListener('click', async () => {
  const b = $('swSpeed'), m = $('swMsg'); b.disabled = true; m.textContent = 'Timing…';
  try { const r = await fetch('api/engine/speed', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}', credentials: 'same-origin'}), j = await r.json();
    m.textContent = !r.ok ? 'Could not run.' : j.ok ? 'Claude login: ' + j.seconds.map(s => s + ' s').join(' · ') + (j.seconds[0] > 20 || j.seconds[j.seconds.length - 1] > 20 ? ' · slow' : ' · fast') : (j.message || 'No answer.'); }
  catch (e) { m.textContent = 'Could not run.'; } b.disabled = false; });
['swHermit', 'swPhantom', 'swClaude', 'swCodex'].forEach(k => $(k).addEventListener('change', saveSwitches));
/* ---- keys (owner only): remembered keys, allowed per organization or workplace ---- */
const KIND = {radar_source: 'Radar source', discord_bot: 'Discord bot', youtube: 'YouTube', reddit: 'Reddit', other: 'Other'};
async function kpost(path, body) {
  const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
  const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'Could not do that'); return d;
}
async function keys() {
  if (!ME || !ME.is_owner) return; $('keys').hidden = false;
  try {
    const [kd, ov] = await Promise.all([api('api/keys'), api('api/overview')]);
    const orgs = await Promise.all(ov.organizations.map(async o => ({id: o.id, name: o.name, wps: (await api(`api/orgs/${o.id}/workplaces`)).workplaces})));
    const msg = $('kmsg'), box = clear($('keylist'));
    if (!kd.keys.length) box.append(h('p', {class: 'empty'}, 'No keys yet. Radar tells Hermit about each new key, or remember one below.'));
    kd.keys.forEach(k => {
      const has = (o, w) => k.grants.some(g => g.org_id === o && g.workplace_id === w);
      const tick = (o, w, text) => { const cb = h('input', {type: 'checkbox', 'aria-label': text}); cb.checked = has(o, w);
        cb.addEventListener('change', async () => { try { await kpost('api/keys/grant', {id: k.id, org_id: o, workplace_id: w, allowed: cb.checked}); msg.textContent = 'Saved.'; keys(); } catch (e) { msg.textContent = e.message; cb.checked = !cb.checked; } });
        return h('label', {class: 'tick'}, cb, ' ' + text); };
      const secret = h('code', {class: 'sec', hidden: true});
      box.append(h('div', {class: 'wp', style: 'cursor:default'},
        h('b', {}, k.label), h('small', {}, `${KIND[k.kind] || k.kind} · fingerprint ${k.fingerprint} · ${k.revoked ? 'Revoked' : k.grants.length ? 'Allowed for ' + k.grants.length : 'Not allowed anywhere yet'} · last used ${k.last_used ? new Date(k.last_used * 1000).toLocaleString() : 'never'}`),
        h('div', {class: 'row'}, h('button', {class: 'ibtn', onclick: async () => { try { const d = await kpost('api/keys/reveal', {id: k.id}); secret.textContent = d.secret; secret.hidden = false; } catch (e) { msg.textContent = e.message; } }}, 'Show key'),
          h('button', {class: 'ibtn', onclick: async () => { try { await kpost('api/keys/revoke', {id: k.id, revoked: !k.revoked}); keys(); } catch (e) { msg.textContent = e.message; } }}, k.revoked ? 'Restore' : 'Revoke')),
        secret,
        ...orgs.map(o => h('div', {class: 'kg'}, h('b', {}, o.name), tick(o.id, 0, 'Whole organization'), ...o.wps.map(w => tick(o.id, w.id, w.name))))));
    });
  } catch (e) { if (e.message !== 'signed out') fail($('keylist'), 'Could not load the keys.'); }
}
$('kadd').addEventListener('click', async () => {
  try { await kpost('api/keys/add', {kind: $('kkind').value, label: $('klabel').value, secret: $('ksecret').value}); $('ksecret').value = ''; $('klabel').value = ''; $('kmsg').textContent = 'Remembered. Now allow it below.'; keys(); }
  catch (e) { $('kmsg').textContent = e.message; }
});
load().then(() => { engine(); keys(); if (window.masterInit) masterInit(); }); setInterval(engine, 30000);
