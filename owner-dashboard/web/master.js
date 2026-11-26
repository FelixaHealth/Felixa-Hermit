/* Hermit Master: tabs, activity, versions and readers, audit log, price. For the platform owner. Customers keep the plain dashboard.
   Uses h, api, clear, fmt, usd, short and ME from app.js. */
(function () {
  const VIEWS = {master: 'v-master', price: 'v-price', distribution: 'v-dist'};
  const TABS = {master: 'tab-master', price: 'tab-price', distribution: 'tab-dist'};
  const money = c => '$' + (c / 100).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
  const ago = ts => { const s = Math.max(0, Math.floor(Date.now() / 1000) - ts); return s < 60 ? 'just now' : s < 3600 ? Math.floor(s / 60) + ' min ago' : s < 86400 ? Math.floor(s / 3600) + ' h ago' : Math.floor(s / 86400) + ' d ago'; };
  const when = ts => new Date(ts * 1000).toLocaleString(undefined, {dateStyle: 'short', timeStyle: 'short'});
  const ICON = {install: 'M12 4v10M8 10l4 4 4-4M5 19h14', download: 'M12 3v12M7 11l5 5 5-5M4 20h16', run: 'M8 5l11 7-11 7z', login: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM4 21c1-5 15-5 16 0', change: 'M4 20l1-4L16.500 4.500a2.100 2.100 0 0 1 3 3L8 19z', open: 'M5 12h14M13 6l6 6-6 6'};
  const icon = k => h('span', {class: 'ic'}, h('svg', {viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true'}, h('path', {d: ICON[k] || ICON.change})));
  const post = async (path, body) => {
    const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), credentials: 'same-origin'});
    const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(d.error || 'Could not do that'); return d;
  };
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  const READERS = {hermit_engine: 'Ollama', claude_login: 'Claude login', word_rules: 'Word rules', unknown: 'Not reported'};
  let days = 30, filt = 'all', bdays = 30, ACT = null, PR = null;

  function spark(a) {
    const mx = Math.max(...a, 1), n = a.length, W = 120, H = 22;
    const d = a.map((v, i) => `${i ? 'L' : 'M'}${(i * W / (n - 1)).toFixed(1)},${(H - 2 - (H - 5) * v / mx).toFixed(1)}`).join('');
    return h('svg', {viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', 'aria-hidden': 'true'}, h('path', {d, fill: 'none', stroke: '#ffc21a', 'stroke-width': 1.6, 'vector-effect': 'non-scaling-stroke'}));
  }

  /* ---- tabs ---- */
  function view(v) {
    if (!VIEWS[v]) v = 'master';
    for (const k in VIEWS) { $(VIEWS[k]).hidden = k !== v; $(TABS[k]).setAttribute('aria-selected', String(k === v)); }
    if (v === 'price') price();
  }
  const route = () => view(location.hash.slice(1));

  /* ---- master ---- */
  function kpis() {
    const a = ACT, wk = a.days === 7 ? 'this period' : 'this week';
    const items = [['Installs', fmt(a.installs), `+${a.installs_week} ${wk}`, '', a.series.installs], ['Downloads', fmt(a.downloads), `+${a.downloads_week} ${wk}`, '', a.series.downloads],
      ['Active workplaces', `${a.active_workplaces} of ${a.workplaces}`, a.quiet_workplaces ? `${a.quiet_workplaces} quiet` : 'all active', a.quiet_workplaces ? 'w' : '', null],
      ['Runs', fmt(a.runs), `${a.days} days`, '', a.series.runs], ['Flags', fmt(a.flags), `${a.high} High Risk`, a.high ? 'w' : '', a.series.flags], ['AI cost', usd(a.cost), 'provider price', '', null]];
    clear($('kpis')).append(...items.map(([l, v, d, c, s]) => h('div', {class: 'card kpi'}, h('div', {class: 'l'}, l), h('div', {class: 'v'}, v), h('div', {class: 'd ' + c}, d), s ? spark(s) : null)));
  }
  function feed() {
    const rows = ACT.feed.filter(e => filt === 'all' || e.kind === filt);
    clear($('feed')).append(...(rows.length ? rows.map(e => h('li', {}, h('span', {class: 't'}, ago(e.ts)), icon(e.kind), h('span', {class: 'e'}, h('b', {}, e.organization || (e.kind === 'login' || e.kind === 'change' ? 'Owner' : 'Anonymous')), ' · ' + e.text))) : [h('li', {}, h('span', {class: 'note'}, 'Nothing yet.'))]));
  }
  async function fleet() {
    const f = await api('/api/fleet'), box = clear($('fleet')), max = Math.max(1, ...f.versions.map(v => v.workplaces));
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
    const d = await api('/api/audit'), box = clear($('auditlist'));
    if (!d.log.length) { box.append(h('p', {class: 'empty'}, 'Nothing yet.')); return; }
    box.append(h('div', {class: 'scroll'}, h('table', {class: 'tbl'}, h('thead', {}, h('tr', {}, ['When', 'Who', 'What', 'Organization', 'Target'].map(t => h('th', {}, t)))),
      h('tbody', {}, ...d.log.slice(0, 25).map(x => h('tr', {}, h('td', {}, when(x.ts)), h('td', {}, x.actor), h('td', {}, x.action === 'login' ? 'Signed in' : x.action), h('td', {}, x.organization || '–'), h('td', {}, x.target || '–')))))));
  }
  async function loadMaster() {
    try { ACT = await api('/api/activity?days=' + days); kpis(); feed(); await Promise.all([fleet(), audit()]); }
    catch (e) { if (e.message !== 'signed out') fail($('kpis'), 'Could not load the activity. Reload the page.'); }
  }

  /* ---- price ---- */
  async function price() {
    try {
      PR = await api('/api/price?days=' + bdays); const s = PR.settings;
      $('p-markup').value = s.markup_pct; $('p-dec').value = (s.deciphier_cents / 100).toFixed(2); $('p-min').value = Math.round(s.min_monthly_cents / 100);
      const tb = q('#bill tbody'), tf = q('#bill tfoot'), b = PR.billing; clear(tb); clear(tf);
      b.organizations.forEach(o => tb.append(h('tr', {title: o.note}, h('td', {}, o.name), h('td', {}, h('span', {class: 'st ' + o.status}, o.status)), h('td', {class: 'n'}, fmt(o.runs)), h('td', {class: 'n'}, short(o.tokens)),
        h('td', {class: 'n'}, money(o.ai_cost_cents)), h('td', {class: 'n'}, o.note === 'Trial, not billed' ? 'Trial' : money(o.usage_cents)), h('td', {class: 'n'}, o.deciphier_qty ? `${o.deciphier_qty} × · ${money(o.deciphier_cents)}` : '–'), h('td', {class: 'n'}, money(o.total_cents)))));
      const t = b.totals; tf.append(h('tr', {}, h('td', {colspan: 2}, 'All organizations'), h('td', {class: 'n'}, fmt(t.runs)), h('td', {class: 'n'}, short(t.tokens)), h('td', {class: 'n'}, money(t.ai_cost_cents)), h('td', {class: 'n'}, money(t.usage_cents)), h('td', {class: 'n'}, money(t.deciphier_cents)), h('td', {class: 'n'}, money(t.total_cents))));
      $('bill-note').textContent = `Last ${b.days} days. Margin on usage ${money(t.margin_cents)}. ${b.prices_confirmed ? '' : 'Provider prices are estimates until you confirm them in pricing.json. '}Trial organizations are not billed.`;
      const pl = PR.price_list, pb = q('#plist tbody'); clear(pb);
      pl.models.forEach(m => pb.append(h('tr', {}, h('td', {}, m.model), h('td', {class: 'n'}, usd(m.cost_in)), h('td', {class: 'n'}, usd(m.cost_out)), h('td', {class: 'n'}, usd(m.price_in)), h('td', {class: 'n'}, usd(m.price_out)))));
      $('pl-note').textContent = `Customer price = our cost + ${pl.markup_pct}%. Word rules and Ollama have no AI cost, so they carry no usage charge.`;
      const sel = $('c-model'), keep = sel.value; clear(sel).append(...pl.models.map(m => h('option', {value: m.model}, m.model))); if (keep) sel.value = keep; calc();
      const org = $('d-org'), ok = org.value; clear(org).append(...b.organizations.map(o => h('option', {value: o.id}, o.name))); if (ok) org.value = ok;
      const pc = clear($('purch'));
      pc.append(PR.purchases.length ? h('table', {class: 'tbl'}, h('thead', {}, h('tr', {}, ['When', 'Organization', 'How many', 'Amount'].map(x => h('th', {}, x)))),
        h('tbody', {}, ...PR.purchases.map(p => h('tr', {}, h('td', {}, when(p.ts)), h('td', {}, p.organization), h('td', {class: 'n'}, p.qty), h('td', {class: 'n'}, money(p.amount_cents)))))) : h('p', {class: 'empty'}, 'No Deciphier purchases recorded yet.'));
    } catch (e) { if (e.message !== 'signed out') fail($('purch'), 'Could not load the prices.'); }
  }
  function calc() {
    if (!PR) return; const m = PR.price_list.models.find(x => x.model === $('c-model').value); if (!m) return;
    const i = Math.max(0, parseFloat($('c-in').value) || 0), o = Math.max(0, parseFloat($('c-out').value) || 0);
    const cost = i * m.cost_in + o * m.cost_out, charge = i * m.price_in + o * m.price_out;
    $('c-res').textContent = `Customer pays ${usd(charge)}. Our cost ${usd(cost)}, margin ${usd(charge - cost)}.`;
  }

  window.masterInit = function () {
    if (!ME || !ME.is_owner) return;
    $('mtabs').hidden = false; $('mm').hidden = false; $('audit').hidden = false; $('totals').hidden = true; $('h1').textContent = 'Organizations';
    qa('.mtab').forEach(t => t.addEventListener('click', () => { history.replaceState(null, '', '#' + t.dataset.v); view(t.dataset.v); }));
    addEventListener('hashchange', route);
    qa('.rng').forEach(b => b.addEventListener('click', () => { days = +b.dataset.r; qa('.rng').forEach(x => x.setAttribute('aria-pressed', String(x === b))); loadMaster(); }));
    qa('.evf').forEach(b => b.addEventListener('click', () => { filt = b.dataset.e; qa('.evf').forEach(x => x.setAttribute('aria-pressed', String(x === b))); if (ACT) feed(); }));
    qa('.brg').forEach(b => b.addEventListener('click', () => { bdays = +b.dataset.r; qa('.brg').forEach(x => x.setAttribute('aria-pressed', String(x === b))); price(); }));
    ['c-model', 'c-in', 'c-out'].forEach(id => $(id).addEventListener('input', calc));
    $('p-save').addEventListener('click', async () => {
      const msg = $('p-msg'), mk = parseInt($('p-markup').value, 10), dc = Math.round(parseFloat($('p-dec').value) * 100), mn = Math.round(parseFloat($('p-min').value) * 100);
      if ([mk, dc, mn].some(Number.isNaN)) { msg.textContent = 'Fill in all three prices.'; return; }
      if (!confirm('Change the prices for every organization?')) return;
      try { await post('/api/price', {markup_pct: mk, deciphier_cents: dc, min_monthly_cents: mn}); msg.textContent = 'Saved.'; price(); } catch (e) { msg.textContent = e.message; }
    });
    $('d-add').addEventListener('click', async () => {
      const msg = $('d-msg'); try { await post('/api/purchases', {org_id: $('d-org').value, qty: parseInt($('d-qty').value, 10) || 1}); msg.textContent = 'Recorded.'; price(); } catch (e) { msg.textContent = e.message; }
    });
    loadMaster(); route(); setInterval(() => { if (!$('v-master').hidden) loadMaster(); }, 60000);
  };
})();
