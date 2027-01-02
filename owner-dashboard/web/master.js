/* Felixa Master: tabs, activity, versions and readers, audit log, price. For the platform owner. Customers keep the plain dashboard.
   Uses h, api, clear, fmt, usd, short and ME from app.js. */
(function () {
  const VIEWS = {master: 'v-master', engine: 'v-engine', models: 'v-models'};         // Overview, Organizations, Personal and Billing share the Master page (a tab shows its blocks); Engine and Trained models are their own pages
  const TABS = {master: 'over', access: 'access', orgs: 'orgs', personal: 'personal', money: 'money'};
  const ALIAS = {billing: 'money', price: 'money', 's-prices': 'money', 's-orgs': 'orgs', 's-audit': 'master:aud', 's-activity': 'master:act', 's-versions': 'master:ver', 's-numbers': 'master', 's-ai': 'master'};      // older addresses still work
  const money = c => '$' + (c / 100).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const ago = ts => { const s = Math.max(0, Math.floor(Date.now() / 1000) - ts); return s < 60 ? 'just now' : s < 3600 ? Math.floor(s / 60) + ' min ago' : s < 86400 ? Math.floor(s / 3600) + ' h ago' : Math.floor(s / 86400) + ' d ago'; };
  const when = ts => new Date(ts * 1000).toLocaleString(undefined, {dateStyle: 'short', timeStyle: 'short'});
  const ICON = {install: 'M12 4v10M8 10l4 4 4-4M5 19h14', download: 'M12 3v12M7 11l5 5 5-5M4 20h16', run: 'M8 5l11 7-11 7z', login: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 21c1-5 15-5 16 0', change: 'M4 20l1-4L16.500 4.500a2.100 2.100 0 0 1 3 3L8 19z', open: 'M5 12h14M13 6l6 6-6 6', ask: 'M4 5h16v11H9l-5 4zM12 8v4M10 10h4', ended: 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v4l3 2', no: 'M6 6l12 12M18 6L6 18'};
  const icon = k => h('span', {class: 'ic'}, h('svg', {viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true'}, h('path', {d: ICON[k] || ICON.change})));
  const post = async (path, body) => {
    const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
    const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'Could not do that'); return d;
  };
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  const READERS = {hermit_engine: 'Ollama', claude_login: 'Claude login', anthropic_api: 'Claude (paid)', openai_api: 'OpenAI (paid)', word_rules: 'Word rules', unknown: 'Not reported'};
  let days = 30, filt = 'all', ACT = null, PR = null;

  function spark(a) {
    const mx = Math.max(...a, 1), n = a.length, W = 120, H = 22;
    const d = a.map((v, i) => `${i ? 'L' : 'M'}${(i * W / (n - 1)).toFixed(1)},${(H - 2 - (H - 5) * v / mx).toFixed(1)}`).join('');
    return h('svg', {viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', 'aria-hidden': 'true'}, h('path', {d, class: 'sp', fill: 'none', stroke: '#ffc21a', 'stroke-width': 1.6, 'vector-effect': 'non-scaling-stroke'}));
  }

  /* ---- tabs ---- */
  const APPS = {'app-hermit': ['Hermit app', 'hermit'], 'app-phantom': ['Phantom', 'phantom'], 'app-community': ['Phantom', 'phantom'], 'app-decipher': ['Decipher', 'decipher']};
  const onId = (id, ev, fn) => { const e = document.getElementById(id); if (e) e.addEventListener(ev, fn); };      // a missing element never stops the rest of the page
  async function appView(v) {                                              // each app has its own dashboard: the same numbers, filtered to that app
    const [name, key] = APPS[v];
    for (const k in VIEWS) $(VIEWS[k]).hidden = true;
    $('v-app').hidden = false; $('v-app').dataset.app = key; $('app-name').textContent = name; { const lg = $('app-logo'); lg.src = key === 'phantom' ? 'phantom-logo.png' : 'hermit-logo.png'; lg.width = 112; lg.height = 112; lg.hidden = false; }
    $('app-open').hidden = key !== 'hermit'; $('app-note').textContent = key === 'hermit' ? 'Numbers from the Hermit app and its gateway.' : '';
    const box = clear($('app-kpis')), feedBox = clear($('app-feed'));
    if (key === 'decipher') {                                              // Decipher is bought on its own: what was bought, by whom, and for how much
      try {
        const lg = $('app-logo'); lg.hidden = true; $('app-note').textContent = '';
        const p = await api('api/price?days=' + days), list = p.purchases || [], qty = list.reduce((s, x) => s + (x.qty || 0), 0), cents = list.reduce((s, x) => s + (x.amount_cents || 0), 0), orgs = new Set(list.map(x => x.org_id)).size;
        box.append(...[['Bought', fmt(qty), list.length + (list.length === 1 ? ' purchase' : ' purchases')], ['Organizations', fmt(orgs), 'hold Decipher'], ['Paid', usd(cents / 100), 'recorded']].map(([l, x, d]) => h('div', {class: 'card kpi'}, h('div', {class: 'l'}, l), h('div', {class: 'v'}, x), h('div', {class: 'd'}, d))));
        feedBox.append(...(list.length ? list.slice(0, 30).map(x => row({ts: x.ts, kind: 'ask', organization: x.organization, text: 'bought ' + x.qty + (x.amount_cents ? ' · ' + usd(x.amount_cents / 100) : '') + (x.note ? ' · ' + x.note : '')})) : [h('li', {}, h('span', {class: 'note'}, 'Nothing yet.'))]));
      } catch (e) { if (e.message !== 'signed out') fail(box, 'Could not load this app. Reload the page.'); }
      return;
    }
    try {
      const a = await api('api/activity?days=' + days + '&app=' + key);
      if (key === 'phantom' && !a.installs && !a.runs && !a.downloads && !a.feed.length) { $('app-note').textContent = 'Phantom is not connected yet. When it runs online and reports here, its numbers appear on this page.'; }
      const wk = a.days === 7 ? 'this period' : 'this week';
      if (window.maccess) await window.maccess.ensure(); const os = (window.maccess && window.maccess.orgs().by[key]) || { total: 0, active: 0 };      // organizations of this app, not workplaces
      const items = [['Installs', fmt(a.installs), `+${a.installs_week} ${wk}`, '', a.series.installs], ['Active organizations', `${os.active} of ${os.total}`, os.total - os.active ? `${os.total - os.active} quiet` : 'all active', os.total - os.active ? 'w' : '', null],
        ['Runs', fmt(a.runs), `${a.runs_live} live · ${a.runs_report} reports`, '', a.series.runs], ['Flags', fmt(a.flags), `${a.high} High Risk`, a.high ? 'w' : '', a.series.flags], ['AI cost', usd(a.cost), 'provider price', '', null]];
      box.append(...items.map(([l, x, d, c, s]) => h('div', {class: 'card kpi'}, h('div', {class: 'l'}, l), h('div', {class: 'v'}, x), h('div', {class: 'd ' + c}, d), s ? spark(s) : null)));
      feedBox.append(...(a.feed.length ? a.feed.slice(0, 20).map(row) : [h('li', {}, h('span', {class: 'note'}, 'Nothing yet.'))]));
    } catch (e) { if (e.message !== 'signed out') fail(box, 'Could not load this app. Reload the page.'); }
  }
  function panel(p) {                                                       // the Overview card: Activity, Versions and readers, Sign-ins and changes
    const g = $('ptab-card'); if (!g) return; g.dataset.p = p;
    qa('#itabs button').forEach(b => b.setAttribute('aria-selected', String(b.dataset.p === p)));
  }
  function initTabs() {
    const g = $('ptab-card'); if (!g || $('itabs')) return;
    g.before(h('div', {class: 'itabs', id: 'itabs', role: 'tablist', 'aria-label': 'Overview', 'data-t': 'over'}, ...[['act', 'Activity'], ['ver', 'Versions and readers'], ['aud', 'Sign-ins and changes']].map(([p, l]) => h('button', {type: 'button', role: 'tab', 'data-p': p, onclick: () => panel(p)}, l))));
    g.append($('audit')); $('audit').open = true; panel('act');
  }
  let allcols = false; try { allcols = localStorage.getItem('hermit.master.allcols') === '1'; } catch (e) { /* no storage */ }
  const COLS = {over: ['name', 'status', 'last active'], personal: ['name', 'apps', 'status', 'last active'], orgs: ['name', 'plan', 'status', 'setup', 'people', 'monthly fee', 'last active']};
  function columns() {                                                      // the table of organizations: a few columns by default, all of them with one button
    const tbl = $('orgtable'); if (!tbl || !tbl.tHead || !tbl.tHead.rows[0]) return;
    const tab = ({orgs: 'orgs', personal: 'personal'})[$('v-master').dataset.tab] || 'over', every = tab === 'orgs' && allcols, show = new Set(tab === 'orgs' && innerWidth <= 640 ? COLS.over : COLS[tab]);
    const heads = [...tbl.tHead.rows[0].cells].map(c => c.textContent.trim().toLowerCase().replace(/\s+/g, ' ')), vis = heads.map(x => x !== 'workplaces' && (every || show.has(x)));
    const kind = tab === 'personal' ? 'personal' : 'org', body = [...tbl.tBodies[0].rows].filter(tr => tr.cells.length === heads.length && (tab === 'over' || !tr.dataset.kind || tr.dataset.kind === kind));
    heads.forEach((x, i) => { if (i && body.length && body.every(tr => /^(|–|-)$/.test(tr.cells[i].textContent.trim()))) vis[i] = false; });      // a column with nothing in it takes no room
    tbl.querySelectorAll('tr').forEach(tr => { if (tr.cells.length === heads.length) [...tr.cells].forEach((c, i) => { c.hidden = !vis[i]; }); });
    const b = $('allcols'); if (b) { b.setAttribute('aria-pressed', String(allcols)); b.title = b.dataset.label = allcols ? 'Fewer columns' : 'All columns'; b.setAttribute('aria-label', b.title); }
  }
  function view(v) {
    if (ALIAS[v]) { const [t, p] = ALIAS[v].split(':'); if (p) panel(p); try { history.replaceState(null, '', '#' + t); } catch (e) { /* none */ } v = t; }
    const bar = $('ptabs'), sub = $('psub');
    if (APPS[v]) { if (bar) bar.hidden = !(ME && ME.is_owner); if (sub) sub.hidden = true; qa('#ptabs a').forEach(a => a.setAttribute('aria-current', 'false')); appView(v); return; }
    $('v-app').hidden = true;
    if (v === 'orgs' || v === 'personal') { if (window.maccess) window.maccess.go(v === 'personal' ? 'people' : 'orgs'); try { history.replaceState(null, '', '#access'); } catch (e) { /* none */ } v = 'access'; }      // the two lists are tabs of Manage Access
    let key = v; if (TABS[v]) { $('v-master').dataset.tab = TABS[v]; v = 'master'; }
    if (!VIEWS[v]) { v = 'master'; key = 'master'; $('v-master').dataset.tab = 'over'; }
    for (const k in VIEWS) $(VIEWS[k]).hidden = k !== v;
    if (bar && ME && ME.is_owner) { bar.hidden = false; qa('#ptabs a').forEach(a => a.setAttribute('aria-current', a.dataset.v === (key === 'models' ? 'engine' : key) ? 'page' : 'false')); }
    if (sub) { sub.hidden = !(key === 'engine' || key === 'models'); qa('#psub a').forEach(a => a.setAttribute('aria-current', a.dataset.v === key ? 'page' : 'false')); }
    { const t = $('v-master').dataset.tab, tt = $('orgtitle'); if (tt) tt.textContent = t === 'personal' ? 'Users' : 'Organizations'; { const ft = q('#orgs-foot td'); if (ft) ft.textContent = t === 'personal' ? 'All users' : 'All organizations'; } const h1 = $('h1'); if (h1 && ME && ME.is_owner) h1.textContent = t === 'personal' ? 'All users' : 'All organizations'; }
    if (typeof closePanel === 'function' && !$('panel').hidden) closePanel();      // the details of one account stay with the tab they were opened in
    if (key === 'access' && window.maccess) window.maccess.show();
    if (key === 'money' && window.mxBilling) window.mxBilling.init();
    columns(); window.scrollTo(0, 0);
    if (v === 'models') models();
    if (v === 'engine') { readerIcons(); engines(); }
  }
  const pct = v => v === null || v === undefined ? '–' : (v * 100).toFixed(1) + '%';
  async function models() {
    try {
      const d = await api('api/models'), tb = q('#mtbl tbody'); clear(tb);
      clear($('mlive')).append(h('div', {class: 'ollama'}, h('span', {class: 'dot ' + (d.active ? 'ok' : '')}),
        h('span', {}, d.active ? `Live: ${d.active.version} (${d.active.ollama_model}), since ${d.active.date}` : 'No fine-tuned model is live. Hermit uses the model set in HERMIT_OLLAMA_MODEL.'), h('span', {})));
      d.models.forEach(m => { const r = m.report || {}; tb.append(h('tr', {title: m.gate_reason || ''}, h('td', {}, m.version + (m.live ? ' · live' : '')), h('td', {}, m.date),
        h('td', {}, h('span', {class: 'pill' + (m.gate === 'pass' ? '' : ' warn')}, m.gate)), h('td', {}, m.status), h('td', {class: 'n'}, m.n_train_chats === null || m.n_train_chats === undefined ? '–' : fmt(m.n_train_chats)),
        h('td', {class: 'n'}, fmt(m.n_heldout_chats || 0)), h('td', {class: 'n'}, pct(r.T_exact)), h('td', {class: 'n'}, pct(r.I_exact)), h('td', {class: 'n'}, pct(r.E_exact)),
        h('td', {class: 'n'}, pct(r.high_risk_recall)), h('td', {class: 'n'}, r.false_alarms_per_100 === null || r.false_alarms_per_100 === undefined ? '–' : r.false_alarms_per_100.toFixed(1)))); });
      $('mnote').textContent = d.models.length ? 'Only a model whose gate passed can be live. A gate needs at least 30 held-out chats. Numbers only: no chat text is stored here.' : 'No trained model yet. Nothing is wrong: the owner\'s Mac sends each training run here when it finishes. The AI models you can give to organizations are on the Engine page.';
    } catch (e) { if (e.message !== 'signed out') fail($('mnote'), 'Could not load the models.'); }
    try {                                                                         // the outside AI models of the price list, with the organizations that use each
      if (!PR) await price();
      let orgs = null; try { orgs = (await api('api/license/admin/overview')).orgs.filter(o => !o.removed); } catch (e) { /* the licence layer is off */ }
      const used = m => orgs === null ? '–' : (orgs.filter(o => (o.engine_models || []).includes(m)).map(o => o.org_name).join(', ') || 'none');
      const tb = q('#mpricelist tbody'); clear(tb).append(...PR.price_list.models.map(m => h('tr', {}, h('td', {}, m.label), h('td', {}, m.provider || '–'), h('td', {class: 'n'}, `${usd(m.cost_in)} / ${usd(m.cost_out)}`), h('td', {}, used(m.model)))));
    } catch (e) { /* the list stays empty */ }
  }
  const route = () => view(location.hash.slice(1));

  /* ---- master ---- */
  let paintActions = null, paintOrgsNow = null; document.addEventListener('access-orgs', e => { if (paintOrgsNow) paintOrgsNow(e.detail); });
  let _unused = null; document.addEventListener('access-count', e => { if (paintActions) paintActions(e.detail); });
  function kpis() {
    const a = ACT, wk = a.days === 7 ? 'this period' : 'this week';
    const items = [['Runs', fmt(a.runs), `${a.runs_live} live · ${a.runs_report} reports`, '', a.series.runs], ['Flags', fmt(a.flags), `${a.high} High Risk`, a.high ? 'w' : '', a.series.flags], ['AI cost', usd(a.cost), 'provider price', '', null]];
    const todo = h('a', {class: 'card kpi act', href: '#access', title: 'Open Manage Access'}, h('div', {class: 'l'}, 'Actions'), h('div', {class: 'v'}, '–'), h('div', {class: 'd'}, ''));
    const paint = n => { todo.querySelector('.v').textContent = String(n); const d = todo.querySelector('.d'); d.textContent = n ? 'need you' : 'all clear'; d.className = 'd ' + (n ? 'w' : ''); todo.classList.toggle('hot', n > 0); };
    if (window.maccess) { paint(window.maccess.needs()); window.maccess.refresh(); }
    paintActions = paint;
    const orgc = h('a', {class: 'card kpi act', href: '#access', title: 'Open the organizations'}, h('div', {class: 'l'}, 'Active organizations'), h('div', {class: 'v'}, '–'), h('div', {class: 'd'}, ''));
    orgc.addEventListener('click', ev => { if (window.maccess) { ev.preventDefault(); window.maccess.go('orgs'); } });
    const paintOrgs = s => { orgc.querySelector('.v').textContent = s.total ? s.active + ' of ' + s.total : '0'; const d = orgc.querySelector('.d'); const q = s.total - s.active; d.textContent = q ? q + ' quiet' : 'all active'; d.className = 'd ' + (q ? 'w' : ''); };
    if (window.maccess) paintOrgs(window.maccess.orgs()); paintOrgsNow = paintOrgs;
    clear($('kpis')).append(todo, orgc, ...items.map(([l, v, d, c, s]) => h('div', {class: 'card kpi'}, h('div', {class: 'l'}, l), h('div', {class: 'v'}, v), h('div', {class: 'd ' + c}, d), s ? spark(s) : null)));
  }
  const row = e => {
    const body = [h('span', {class: 't'}, ago(e.ts)), icon(e.icon || e.kind), h('span', {class: 'e', title: (e.organization ? e.organization + ' · ' : '') + e.text}, h('b', {}, e.organization || (e.kind === 'login' || e.kind === 'change' ? 'Owner' : 'Anonymous')), ' · ' + e.text)];
    if (e.organization && !e.url && window.maccess) return h('li', {class: 'ask'}, h('a', {href: '#access', title: 'Open ' + e.organization, onclick: ev => { ev.preventDefault(); window.maccess.open(e.organization); }}, ...body));      // a row about an account opens that account
    return e.url ? h('li', {class: 'ask'}, h('a', {href: e.url}, ...body)) : h('li', {}, ...body);
  };
  function feed() {
    const rows = ACT.feed.filter(e => filt === 'all' || e.kind === filt);
    clear($('feed')).append(...(rows.length ? rows.map(row) : [h('li', {}, h('span', {class: 'note'}, 'Nothing yet.'))]));
  }
  const SPARK = () => { const n = 'http://www.w3.org/2000/svg', v = document.createElementNS(n, 'svg'); v.setAttribute('viewBox', '0 0 24 24'); v.setAttribute('width', '14'); v.setAttribute('height', '14'); v.setAttribute('aria-hidden', 'true');
    for (let i = 0; i < 6; i++) { const l = document.createElementNS(n, 'path'); l.setAttribute('d', 'M12 3v18'); l.setAttribute('stroke', 'currentColor'); l.setAttribute('stroke-width', '2.6'); l.setAttribute('stroke-linecap', 'round'); l.setAttribute('transform', 'rotate(' + i * 30 + ' 12 12)'); v.append(l); } return v; };
  const ICONS = {
    claude_login: () => SPARK(),
    openai_login: () => { const n = 'http://www.w3.org/2000/svg', v = document.createElementNS(n, 'svg'); v.setAttribute('viewBox', '0 0 24 24'); v.setAttribute('width', '14'); v.setAttribute('height', '14'); v.setAttribute('aria-hidden', 'true');
      const p = document.createElementNS(n, 'path'); p.setAttribute('d', 'M12 2.8l7.6 4.4v9.6L12 21.2l-7.6-4.4V7.2zM12 2.8v18.4M4.4 7.2l15.2 9.6M19.6 7.2L4.4 16.8'); p.setAttribute('fill', 'none'); p.setAttribute('stroke', 'currentColor'); p.setAttribute('stroke-width', '1.8'); p.setAttribute('stroke-linejoin', 'round'); v.append(p); return v; }};
  const aiIcon = (key, name) => ICONS[key] || (() => h('b', {}, name.charAt(0)));        // an AI added later gets its first letter until it has its own icon
  const pic = body => () => { const v = new DOMParser().parseFromString('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" class="pic">' + body + '</svg>', 'image/svg+xml').documentElement; return document.importNode(v, true); };
  const frog = pic('<path d="M3.6 15.2c0-3.2 3.6-5.6 8.4-5.6s8.4 2.4 8.4 5.6c0 3-3.6 5-8.4 5s-8.4-2-8.4-5z"/><circle cx="7.6" cy="8.6" r="2.6"/><circle cx="16.4" cy="8.6" r="2.6"/><circle cx="7.6" cy="8.5" r=".9" fill="currentColor"/><circle cx="16.4" cy="8.5" r=".9" fill="currentColor"/><path d="M7.6 16c2.8 2.2 6.8 2.2 8.8 0"/><path d="M11 13.2h.01M13 13.2h.01"/>');        // Phantom: a frog
  const crab = pic('<path d="M6.5 14.5c0-2.8 2.4-4.6 5.5-4.6s5.5 1.8 5.5 4.6c0 2.4-2.4 3.6-5.5 3.6s-5.5-1.2-5.5-3.6z"/><path d="M10 9.9V7.4M14 9.9V7.4"/><circle cx="10" cy="6.7" r=".9" fill="currentColor"/><circle cx="14" cy="6.7" r=".9" fill="currentColor"/><path d="M6.6 13.2C4.6 12.6 3.6 11 3.6 8.8"/><path d="M3.6 8.8c-1.4-.6-1.8-2.2-1.2-3.5 1 .2 1.8 1 2 2M3.6 8.8c.4-1.6 1.7-2.4 3-2.2-.1 1.4-1.2 2.3-3 2.2z"/><path d="M17.4 13.2c2-.6 3-2.2 3-4.4"/><path d="M20.4 8.8c1.4-.6 1.8-2.2 1.2-3.5-1 .2-1.8 1-2 2M20.4 8.8c-.4-1.6-1.7-2.4-3-2.2.1 1.4 1.2 2.3 3 2.2z"/><path d="M8 17.6l-1.8 2.2M10.2 18.1l-.8 2.4M13.8 18.1l.8 2.4M16 17.6l1.8 2.2"/>');        // Hermit: a crab
  const readerIcons = () => qa('#readers [data-ic]').forEach(n => { if (n.firstChild) return; const k = n.dataset.ic; n.append((k === 'hermit' ? crab : k === 'phantom' ? frog : aiIcon(k, k))()); });      // the same icons as the connection tiles on Overview
  function signin(key, name, r) {                         // the sign-in steps open in one strip under the tiles, no pop-up
    const box = clear($('aisign')); box.hidden = false;
    const fresh = h('button', {class: 'ibtn', title: 'Start a new sign-in with a new link and code', onclick: async ev => { ev.currentTarget.disabled = true; try { signin(key, name, await post('api/reader/' + key + '/reconnect', {fresh: true})); } catch (x) {} }}, 'New link');
    const close = h('button', {class: 'ibtn', title: 'Close', onclick: () => { box.hidden = true; ollama(); }}, 'Close');
    if (!r.started) { box.append(h('b', {}, name), h('span', {class: 'grow'}, r.note), close); return; }
    const link = r.url ? h('a', {class: 'ibtn claude', href: r.url, target: '_blank', rel: 'noopener'}, '1  Open sign-in') : h('span', {}, 'Starting. Press Reconnect again.');
    if (!r.paste) { box.append(h('b', {}, name), link, r.code ? h('span', {}, '2  Type this code there: ', h('b', {class: 'ecode'}, r.code)) : h('span', {}, r.note), h('span', {class: 'grow'}), h('button', {class: 'ibtn pri', onclick: () => { box.hidden = true; ollama(); }}, 'Done')); return; }
    const inp = h('input', {type: 'text', placeholder: 'Paste the code from the page', autocomplete: 'off', 'aria-label': 'Sign-in code'}), msg = h('span', {class: 'note'});
    box.append(h('b', {}, name), link, h('span', {}, '2'), inp, h('button', {class: 'ibtn pri', onclick: async ev => { const b = ev.currentTarget; b.disabled = true; msg.className = 'note hk-busy'; msg.textContent = 'Checking…';
      try { const d = await post('api/reader/' + key + '/code', {code: inp.value}); msg.textContent = d.note; if (d.ok) setTimeout(() => { box.hidden = true; ollama(); }, 900); } catch (x) { msg.textContent = 'Could not check the code.'; }
      b.disabled = false; }}, 'Connect'), msg, h('span', {class: 'grow'}), fresh, close);
  }
  let engSeq = 0;
  async function ollama() {
    const my = ++engSeq;                                   // the tiles are built first and swapped in at once, so overlapping refreshes never double them
    try {
      const e = await api('api/engines');
      if (my !== engSeq) return;
      const tile = (key, name, on, hint, full, icon, btn) => h('div', {class: 'tile ' + (on ? 'on' : 'off'), title: [hint, full].filter(Boolean).join(' \u2014 ')},
        h('span', {class: 'eic big'}, icon), h('div', {class: 'tt'}, h('b', {}, name), h('span', {class: 'tstat'}, on ? 'Connected' : 'Not connected')), h('p', {class: 'th'}, hint), btn || h('span', {}));
      let en = {}; try { en = await api('api/engine'); } catch (x) { /* the tile then says it is waiting */ }
      const items = [];
      const he = e.hermit_engine;
      items.push(tile('hermit', 'Hermit engine', he.state === 'on', he.state === 'on' ? he.model : 'Runs on your Mac. Waiting for the link.', he.advice, crab(),
        he.state === 'on' ? null : h('button', {class: 'ibtn claude', title: 'Start the Hermit engine again', onclick: async ev => { const b = ev.currentTarget; b.disabled = true; try { await post('api/ollama/fix', {}); } catch (x) {} setTimeout(ollama, 1500); }}, 'Reconnect')));
      const phOff = (en.engines || {}).phantom === false, phRun = (en.families || []).includes('phantom');
      items.push(tile('phantom', 'Phantom engine', !phOff && phRun, phOff ? 'Switched off.' : phRun ? 'Community health, vibe check and more' : 'Not running on the engine yet (HERMIT_PHANTOM).', 'Phantom has its own algorithm, separate from Hermit. It reads with Ollama on your Mac.', frog()));
      for (const c of e.list.filter(x => x.kind === 'login')) {
        const on = c.state === 'on';
        items.push(tile(c.key, c.label, on, on ? 'Testing only' : !c.installed ? 'The command is missing on this server.' : !c.logged_in ? 'Signed out. Press Reconnect.' : 'Switched off.', c.advice, aiIcon(c.key, c.label)(),
          on || !c.installed ? null : h('button', {class: 'ibtn claude', title: 'Sign in again', onclick: async ev => { const b = ev.currentTarget; b.disabled = true; try { signin(c.key, c.label, await post('api/reader/' + c.key + '/reconnect', {})); } catch (x) {} b.disabled = false; }}, 'Reconnect')));
      }
      clear($('ollama')).append(...items);
    } catch (e) { if (e.message !== 'signed out' && my === engSeq) clear($('ollama')).append(h('span', {class: 'note'}, 'Could not check the AI connections.')); }
  }
  setInterval(() => { if (!document.hidden && $('ollama')) ollama(); }, 30000);
  async function fleet() {
    const f = await api('api/fleet'), box = clear($('fleet')), max = Math.max(1, ...f.versions.map(v => v.workplaces));
    const bar = (list, kind) => list.map(v => {
      const el = h('div', {class: 'frow'}, h('span', {}, v.name === 'unknown' ? 'Not reported' : kind === 'rd' ? (READERS[v.name] || v.name) : 'v' + v.name), h('span', {}), h('em', {}, v.workplaces));
      const b = h('i', {class: 'bar' + (kind === 'ver' && v.name !== f.latest ? ' old' : '')}); b.setAttribute('data-w', Math.round(100 * v.workplaces / max)); el.children[1].append(b); el.children[1].setAttribute('role', 'img'); el.children[1].setAttribute('aria-label', v.workplaces + ' workplaces');
      return el;
    });
    box.append(h('div', {class: 'fh'}, 'App version, newest is v' + f.latest), ...bar(f.versions, 'ver'), h('div', {class: 'fh'}, 'Reader'), ...bar(f.readers, 'rd'),
      ...(f.behind.length ? [h('div', {class: 'fh'}, 'Behind'), h('p', {class: 'note'}, f.behind.map(b => `${b.organization}, ${b.workplace} (v${b.version})`).join('; '))] : []));
    const p = $('behind'); p.hidden = !f.behind.length; p.className = 'pill warn'; p.textContent = f.behind.length + ' behind';
    qa('#fleet .bar').forEach(b => b.classList.add('w' + (Math.round(b.getAttribute('data-w') / 5) * 5)));
  }
  async function audit() {
    const d = await api('api/audit'), box = clear($('auditlist'));
    if (!d.log.length) { box.append(h('p', {class: 'empty'}, 'Nothing yet.')); return; }
    box.append(h('div', {class: 'scroll'}, h('table', {class: 'tbl'}, h('thead', {}, h('tr', {}, ['When', 'Who', 'What', 'Organization', 'Target'].map(t => h('th', {}, t)))),
      h('tbody', {}, ...d.log.slice(0, 25).map(x => h('tr', {}, h('td', {}, when(x.ts)), h('td', {}, x.actor), h('td', {}, x.action === 'login' ? 'Signed in' : x.action), h('td', {}, x.organization || '–'), h('td', {}, x.target || '–')))))));
  }
  async function loadMaster() {
    try { ACT = await api('api/activity?days=' + days); kpis(); feed(); await Promise.all([fleet(), audit(), ollama(), price()]); }
    catch (e) { if (e.message !== 'signed out') fail($('kpis'), 'Could not load the activity. Reload the page.'); }
  }

  /* ---- the monthly fee, in the Organizations table: Live fee, Reports fee, Deciphier and the monthly total next to the numbers of each organization ---- */
  const BILL_COLS = ['Live fee', 'Reports fee', 'Deciphier', 'Monthly fee'];
  function decorateOrgs() {
    const tbl = $('orgtable'); if (!tbl || !PR || !PR.billing) return;
    const b = PR.billing, by = Object.fromEntries(b.organizations.map(o => [o.id, o])), head = tbl.tHead.rows[0];
    qa('#orgtable .bill-th, #orgtable .bill-td').forEach(n => n.remove());
    const last = head.lastElementChild, costTh = $('thCost'); if (costTh) costTh.textContent = 'AI cost';
    BILL_COLS.forEach(t => head.insertBefore(h('th', {class: 'n bill-th'}, t), last));
    const costIdx = costTh ? [...head.children].indexOf(costTh) : -1;
    qa('#orgs tr[data-id]').forEach(tr => {
      const o = by[tr.dataset.id], lastTd = tr.lastElementChild;
      const cells = !o ? ['–', '–', '–', '–'] : [feeCell(o, 'live'), feeCell(o, 'report'), o.deciphier_qty ? `${o.deciphier_qty} × · ${money(o.deciphier_cents)}` : '–', money(o.total_cents)];
      if (o && costIdx >= 0 && tr.children[costIdx]) tr.children[costIdx].textContent = money(o.ai_cost_cents);   // the AI cost of the same period as the fees
      cells.forEach((t, i) => tr.insertBefore(h('td', {class: 'n bill-td' + (i === 3 ? ' tot' : ''), title: o ? o.note : ''}, t), lastTd));
    });
    const foot = $('orgs-foot'), t = b.totals; clear(foot);
    if (b.organizations.length) {                                                                // a totals row with one cell per column
      const cols = [...head.children], totals = {[costTh ? cols.indexOf(costTh) : -1]: money(t.ai_cost_cents)};
      const first = cols.length - BILL_COLS.length - 1;                                           // the first fee column
      [t.live_usage_cents, t.report_usage_cents, t.deciphier_cents, t.total_cents].forEach((v, i) => { totals[first + i] = money(v); });
      foot.append(h('tr', {class: 'orgs-total'}, ...cols.map((c, i) => h('td', {class: totals[i] ? 'n' : ''}, i === 0 ? ($('v-master').dataset.tab === 'personal' ? 'All users' : 'All organizations') : (totals[i] || '')))));
    }
    $('bill-note').textContent = `Last ${b.days} days, the period chosen above. Fees: the AI cost at list price plus any markup and per-1,000-message fee you set, Live and Reports apart. ${b.prices_confirmed ? '' : 'Engine prices are estimates until you confirm them in the price list.'}`;
  }
  document.addEventListener('orgs-rendered', decorateOrgs);

  /* ---- the Engine page: every reader and every engine of the price list, with who uses it ---- */
  /* ---- who has Hermit and Phantom: one On/Off per organization and product (the owner's switch; a purchase sets the same one) ---- */
  const acctSets = async () => { try { const os = (await api('api/overview')).organizations; return {gone: new Set(os.filter(o => o.removed || o.archived).map(o => o.id)), personal: new Set(os.filter(o => o.personal).map(o => o.id))}; } catch (e) { return {gone: new Set(), personal: new Set()}; } };
  const goneIds = async () => (await acctSets()).gone;      // a removed or archived organization leaves every Engine list
  async function productSwitches() {
    const box = $('prodsw'); if (!box) return;
    try {
      const sets = await acctSets(), gone = sets.gone, list = ((await api('api/addons')).addons || []).filter(o => !gone.has(o.org_id));
      const cnt = $('prodcount'); if (cnt) cnt.textContent = list.length || '';
      const btn = (o, product, label) => { const on = o[product + '_switch'];
        return h('button', {class: 'pchip' + (on ? ' on' : ''), 'aria-pressed': String(on), title: `${label}: ${on ? 'On' : 'Off'} for ${o.organization}`, onclick: async () => {
          if (!confirm(`${on ? 'Turn off' : 'Turn on'} ${label} for ${o.organization}?`)) return;
          try { await post('api/addons', {org_id: o.org_id, addon: product, enabled: !on}); productSwitches(); } catch (e) { fail(box, e.message); } }}, (product === 'hermit' ? crab : frog)(), h('span', {}, on ? 'On' : 'Off')); };
      clear(box).append(list.length ? h('div', {class: 'prodrows'}, ...list.map(o => h('div', {class: 'prodrow'}, h('span', {class: 'pn', title: o.organization}, o.organization), o.trial ? h('span', {class: 'tpill', title: 'Trial: everything is open'}, 'Trial') : h('span', {}), btn(o, 'hermit', 'Hermit'), sets.personal.has(o.org_id) ? h('span', {}) : btn(o, 'phantom', 'Phantom')))) : h('p', {class: 'empty'}, 'No organizations yet.'));
    } catch (e) { if (e.message !== 'signed out') clear(box).append(h('p', {class: 'note'}, 'Could not load the switches. Reload the page.')); }
  }
  async function engines() {
    productSwitches();
    const tb = q('#enginelist tbody'), note = $('enginenote');
    try {
      if (!PR) await price();
      let orgs = null; try { orgs = (await api('api/license/admin/overview')).orgs.filter(o => !o.removed); } catch (e) { /* the licence layer is off: no counts */ }
      let sw = {}, fam = ['hermit'], eng = {}; try { const en = await api('api/engine'); sw = en.switches || {}; fam = en.families || fam; eng = en.engines || {}; } catch (e) { /* none */ }
      const links = list => list === null ? '–' : list.length ? h('span', {}, ...list.flatMap((o, i) => [i ? ', ' : '', h('a', {href: 'organization.html?org=' + encodeURIComponent(o.org_id)}, o.org_name)])) : 'none';
      const using = f => orgs === null ? null : orgs.filter(f);
      const rows = [
        ['Hermit engine', 'Reader', 'Your Mac (Ollama)', 'no AI cost', eng.hermit === false ? 'Off' : 'On', links(using(o => o.engine === 'engine' || o.engine === 'engine_claude'))],
        ['Claude login', 'Reader', 'Anthropic', 'no per-token cost', sw.claude_login ? 'On' : 'Off', links(using(o => o.engine === 'claude_login' || o.engine === 'engine_claude'))],
        ['OpenAI login', 'Reader', 'OpenAI', 'no per-token cost', sw.codex_login ? 'On' : 'Off', links(using(o => (o.engine_models || []).includes('openai_login')))],
        ['Phantom engine', 'Engine', 'Your Mac (Ollama), own algorithm: community health, vibe check and more', 'no AI cost', eng.phantom === false ? 'Off' : fam.includes('phantom') ? 'On' : 'On, not running on the engine (HERMIT_PHANTOM)', links(using(o => (o.engine_models || []).includes('phantom')))],
        ...PR.price_list.models.map(m => [m.label, 'API engine', m.provider || '–', `${usd(m.cost_in)} / ${usd(m.cost_out)}`, 'needs a key per organization', links(using(o => (o.engine_models || []).includes(m.model)))]),
      ];
      { const cc = $('enginecount'); if (cc) cc.textContent = rows.length; }
      clear(tb).append(...rows.map(r => h('tr', {}, h('td', {}, r[0]), h('td', {}, r[1]), h('td', {}, r[2]), h('td', {class: 'n'}, r[3]), h('td', {}, r[4]), h('td', {}, r[5]))));
      note.textContent = `${rows.length} engines. Each organization chooses its engines in its own folder (Organizations button, Engine). The switches of the Claude and OpenAI logins are above.`;
    } catch (e) { if (e.message !== 'signed out') note.textContent = 'Could not load the engines.'; }
  }

  /* ---- price ---- */
  const feeCell = (o, k) => o.note === 'Trial, not billed' ? 'Trial' : money(o[k].usage_cents);
  async function price() {
    try {
      PR = await api('api/price?days=' + days); const s = PR.settings;
      $('p-rm').value = s.report_markup_pct; $('p-lm').value = s.live_markup_pct; $('p-r1k').value = (s.report_per_1k_cents / 100).toFixed(2); $('p-l1k').value = (s.live_per_1k_cents / 100).toFixed(2);
      $('p-min').value = Math.round(s.min_monthly_cents / 100); $('p-dec').value = (s.deciphier_cents / 100).toFixed(2); $('p-env').value = (s.environment_per_use_cents / 100).toFixed(2);
      const b = PR.billing; decorateOrgs();
      const pl = PR.price_list, pb = q('#plist tbody'); clear(pb);
      pl.models.forEach(m => pb.append(h('tr', {}, h('td', {}, m.label), h('td', {}, m.provider || '–'), h('td', {class: 'n'}, usd(m.cost_in)), h('td', {class: 'n'}, usd(m.cost_out)),
        h('td', {class: 'n'}, `${usd(m.report_in)} / ${usd(m.report_out)}`), h('td', {class: 'n'}, `${usd(m.live_in)} / ${usd(m.live_out)}`))));
      { const pc = $('pricecount'); if (pc) pc.textContent = pl.models.length; } $('pl-note').textContent = `${pl.models.length} engines. Reports markup ${pl.report_markup_pct}%, Live markup ${pl.live_markup_pct}%. Ollama and word rules have no AI cost.`;
      const sel = $('c-model'), keep = sel.value; clear(sel).append(...pl.models.map(m => h('option', {value: m.model}, m.label))); if (keep) sel.value = keep; calc();
      const gone = await goneIds();
      const ev = clear($('envs')), live = b.organizations.filter(o => !gone.has(o.id));
      ev.append(...live.map(o => { const on = o.environment.enabled;
        return h('div', {class: 'envrow'}, h('span', {}, o.name), h('span', {class: 'muted'}, `${fmt(o.environment.searches)} searches · ${money(o.environment.cents)}`),
          h('button', {class: 'ibtn' + (on ? ' pri' : ''), 'aria-pressed': String(on), onclick: async () => {
            if (!confirm(`${on ? 'Turn off' : 'Turn on'} Environment Setup for ${o.name}?`)) return;
            try { await post('api/addons', {org_id: o.id, addon: 'environment', enabled: !on}); price(); } catch (e) { fail($('envs'), e.message); } }}, on ? 'On' : 'Off')); }));
    } catch (e) { if (e.message !== 'signed out') fail($('envs'), 'Could not load the prices.'); }
  }
  function calc() {
    if (!PR) return; const pl = PR.price_list, m = pl.models.find(x => x.model === $('c-model').value); if (!m) return;
    const live = $('c-mode').value === 'live', i = Math.max(0, parseFloat($('c-in').value) || 0), o = Math.max(0, parseFloat($('c-out').value) || 0), n = Math.max(0, parseFloat($('c-msg').value) || 0);
    const ai = i * (live ? m.live_in : m.report_in) + o * (live ? m.live_out : m.report_out), fee = n / 1000 * (live ? pl.live_per_1k_cents : pl.report_per_1k_cents) / 100;
    $('c-res').textContent = `${live ? 'Live' : 'Reports'}: AI ${usd(ai)} + message fee ${usd(fee)} = ${usd(ai + fee)}.`;
  }

  window.masterInit = function () {
    if (!ME || !ME.is_owner) return;
    onId('app-open', 'click', () => window.hermitOpenAs && window.hermitOpenAs());
    { const SUN = 'M12 3v2M12 19v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M3 12h2M19 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z', MOON = 'M21 12.8A8.5 8.5 0 1 1 11.2 3a6.6 6.6 0 0 0 9.8 9.8z';      // the same switch as the menu: bright or dark for the whole of Master
      const paint = () => { const dark = !!(window.mxTheme && window.mxTheme.dark()), b = $('app-theme'); b.setAttribute('aria-pressed', String(dark)); b.title = dark ? 'Bright view' : 'Dark view'; b.setAttribute('aria-label', b.title); $('app-theme-ic').setAttribute('d', dark ? SUN : MOON); };
      onId('app-theme', 'click', () => window.mxTheme && window.mxTheme.toggle()); document.addEventListener('mxtheme', paint); paint(); }
    initTabs(); $('mm').hidden = false; $('audit').hidden = false; $('totals').hidden = true; $('h1').textContent = 'Organizations';
    addEventListener('hashchange', route); addEventListener('resize', () => { clearTimeout(window.__mxc); window.__mxc = setTimeout(columns, 120); });
    onId('allcols', 'click', () => { allcols = !allcols; try { localStorage.setItem('hermit.master.allcols', allcols ? '1' : '0'); } catch (e) { /* none */ } columns(); });
    if (window.MutationObserver) { let t = 0; const again = () => { clearTimeout(t); t = setTimeout(columns, 60); }; ['orgtable'].forEach(id => new MutationObserver(again).observe($(id), {childList: true, subtree: true})); }
    qa('.rng').forEach(b => b.addEventListener('click', () => { days = +b.dataset.r; qa('.rng').forEach(x => x.setAttribute('aria-pressed', String(x === b))); loadMaster(); }));
    onId('evsel', 'change', () => { filt = $('evsel').value; if (ACT) feed(); });
    ['c-model', 'c-mode', 'c-in', 'c-out', 'c-msg'].forEach(id => $(id).addEventListener('input', calc));
    onId('p-save', 'click', async () => {
      const msg = $('p-msg'), cents = id => Math.round(parseFloat($(id).value) * 100), whole = id => parseInt($(id).value, 10);
      const body = {report_markup_pct: whole('p-rm'), live_markup_pct: whole('p-lm'), report_per_1k_cents: cents('p-r1k'), live_per_1k_cents: cents('p-l1k'), min_monthly_cents: cents('p-min'), deciphier_cents: cents('p-dec'), environment_per_use_cents: cents('p-env')};
      if (Object.values(body).some(Number.isNaN)) { msg.textContent = 'Fill in every price.'; return; }
      if (!confirm('Change the prices for every organization?')) return;
      try { await post('api/price', body); msg.textContent = 'Saved.'; price(); if (window.mxBilling) window.mxBilling.reload(); } catch (e) { msg.textContent = e.message; }
    });
    try { if (!location.hash && !sessionStorage.getItem('mx.start')) { sessionStorage.setItem('mx.start', '1'); history.replaceState(null, '', '#access'); } } catch (e) { /* no storage: the Overview opens */ }      // a new visit starts on Manage Access; the Overview is one tap away
    loadMaster(); route(); setInterval(() => { if (!$('v-master').hidden) loadMaster(); }, 60000);
  };
})();
