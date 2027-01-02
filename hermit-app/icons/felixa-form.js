/* Felixa request form: one design for the free trial and for access requests, in Hermit and in Phantom (docs: Felixa-Free-Trial / Felixa-Access-Form).
   FelixaForm.open({mode:'trial'|'access', logo, onSubmit(data) -> Promise, onBack()}). It draws a full-screen layer inside a shadow root, so the page's own styles cannot touch it. */
(function () {
  var CSS = `
*{box-sizing:border-box}.page{background:#030303;color:#fafafa;font:15px/1.45 Arial,sans-serif;margin:auto;max-width:1170px;padding:32px 4%;color-scheme:dark}header,.row,footer,label.pick{display:flex;align-items:center;gap:14px}header{gap:24px;margin-bottom:28px}img{width:155px;position:absolute;left:-39px;top:-38px}.brand{position:relative;overflow:hidden;width:76px;height:96px;flex:none}h1,h2,p{margin:0}h1{font-size:clamp(29px,4vw,42px);letter-spacing:-1.5px;color:#fff3cd}h2{font-size:20px;letter-spacing:-.4px}p,small{color:#b6b6bd}small{font-size:13px;display:block}form{display:grid;grid-template-columns:39fr 55fr;gap:22px}section,dialog{background:#0e0e10;border:1px solid #303034;border-radius:20px;padding:26px}b,output{color:#ffd55e}[hidden]{display:none!important}label{display:block;font-weight:600;cursor:pointer}.field{margin-top:18px}input:not([type=checkbox],[type=radio]),textarea{display:block;width:100%;background:#060607;border:1px solid #505054;border-radius:10px;margin-top:6px;padding:12px;font:inherit;color:white}textarea{resize:vertical}input:focus-visible,textarea:focus-visible,button:focus-visible{outline:2px solid #ffcb41;outline-offset:3px}input[type=checkbox]{width:18px;height:18px;margin:0;flex:none;accent-color:#ffcb41}hr{border:none;border-top:1px solid #303035;margin:26px 0 20px}.goals{display:flex;flex-wrap:wrap;gap:9px;margin-top:15px}.goals label{border:1px solid #39393e;border-radius:10px;padding:11px;font-size:14px;gap:9px}.goals label:has(:checked){border-color:#d9ac44;background:#261f11}.row{justify-content:space-between;margin-bottom:12px}output{font-size:13px}.item{padding:12px 0;border-top:1px solid #29292c}.item small{font-weight:400;margin-top:2px}.item b{margin-left:auto;font-size:13px;font-weight:500;text-align:right}.item:has(:checked) span{color:#ffdc78}footer{grid-column:1/-1;justify-content:space-between}button{cursor:pointer;border-radius:32px;border:1px solid #edb948;background:linear-gradient(#a66520,#452607);color:white;font:bold 16px Arial;padding:15px 42px}button:hover{filter:brightness(1.18)}dialog{width:min(92%,470px);color:white}dialog::backdrop{background:#000c}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}dialog p{margin:15px 0}
@media(max-width:850px){form{display:block}section{margin-bottom:16px;padding:19px}footer{flex-direction:column-reverse;text-align:center}button[type=submit]{width:100%}header{gap:12px}.page{padding-top:16px}.item{gap:10px!important}.row{flex-wrap:wrap;gap:4px}}
.sizes{display:grid;grid-template-columns:1fr 1fr}.sizes input{margin:0;accent-color:#ffcb41;width:17px;height:17px}.sizes label{white-space:nowrap}.field small{font-weight:400}section{min-width:0}.item{padding:16px 0}

.page{background:radial-gradient(ellipse at 82% 0,#26160c,transparent 38%),#060607}header{gap:18px}header img{position:static;width:104px;mix-blend-mode:screen;mask-image:radial-gradient(circle,#000 48%,transparent 72%)}header b{font-size:12px;letter-spacing:3px;color:#8bdab2}section{background:linear-gradient(135deg,#151517,#0b0b0d 70%);border-color:#ffffff1f;box-shadow:0 10px 36px #0004}.band{background:linear-gradient(100deg,#133027,#0c1916);padding:10px 14px;border-radius:10px;margin:18px 0 6px;display:flex;align-items:center;gap:10px;color:#abedcd;font-size:17px}.band img{position:static;width:38px;mix-blend-mode:screen}.item{padding:14px 10px;border-radius:8px;border:0;border-bottom:1px solid #ffffff10}.item:hover{background:#ffffff06}.item:has(:checked){background:#eabe5310}.item small{line-height:1.45}.item input{accent-color:#ebc478}.item:first-of-type{margin-top:12px}button{background:linear-gradient(#ffdf91,#dca34e);color:#201407;box-shadow:0 3px 16px #e2ae4822}.row{flex-wrap:wrap}output{color:#efc884} @media(max-width:600px){header img{width:70px}h1{font-size:27px}header b{letter-spacing:2px}section{padding:16px}.item{padding:14px 4px}input:not([type=checkbox],[type=radio]),textarea{font-size:16px}}
header img{mask-image:none;height:auto}h3{font-size:15px;color:#efc884;margin:22px 0 5px}.item{padding:10px 8px}.item small{font-size:13.5px}.item input{cursor:pointer}header img{width:82px}.row h2{font-size:19px}
header video{width:150px;height:auto;flex:none;display:block;mix-blend-mode:screen;-webkit-mask-image:linear-gradient(to right,transparent,#000 11%,#000 89%,transparent),linear-gradient(to bottom,transparent,#000 11%,#000 89%,transparent);-webkit-mask-composite:source-in;mask-image:linear-gradient(to right,transparent,#000 11%,#000 89%,transparent),linear-gradient(to bottom,transparent,#000 11%,#000 89%,transparent);mask-composite:intersect}@media(max-width:600px){header video{width:104px}}
h3 img{position:static;left:auto;top:auto;height:34px;width:auto;vertical-align:middle;margin-right:10px;mix-blend-mode:screen;border-radius:6px}
.seg{display:flex;gap:8px;margin:0 0 14px}.seg button{flex:1;height:44px;border-radius:999px;border:1px solid rgba(255,194,26,.6);background:transparent;color:#f2f2ea;font:600 14px Arial,sans-serif;cursor:pointer}.seg button.on{border:0;background:linear-gradient(180deg,#fff0a0,#ffc21a 50%,#ff9a1f);color:#1a1203;font-weight:700}.seg button.on.pers{background:linear-gradient(180deg,#8f2a42,#5e1424 60%,#45101c);color:#f6e6ea;box-shadow:inset 0 1px 0 rgba(255,255,255,.18),0 2px 8px rgba(69,16,28,.5)}.seg button[data-p="1"]{border-color:#6b1a2c}
.dob{display:grid;grid-template-columns:1fr 1.3fr 1.4fr;gap:8px;margin-top:6px}.dob input{margin:0}.plan{margin:6px 0 0;padding:14px;border-radius:14px;border:1px solid #6b1a2c;background:linear-gradient(180deg,rgba(143,42,66,.28),rgba(69,16,28,.55));font-size:14px;line-height:1.5}.plan b{color:#fff0a0}.plan small{color:#a69a84;font-size:12.5px}#dobNote.bad{color:#ff9a8a}
:host{all:initial}.layer{position:fixed;inset:0;z-index:2147483000;overflow:auto;background:#030303;-webkit-overflow-scrolling:touch}.page{min-height:100%}
.back{background:none;border:0;padding:0 0 14px;margin:0;color:#ffd55e;font:15px Arial,sans-serif;text-decoration:underline;text-underline-offset:3px;border-radius:0;cursor:pointer;width:auto}.back:hover{filter:none}
.bad{color:#ffb3a8}button[disabled]{opacity:.5;cursor:wait}
`;
  var GROUPS = [
['Escalation and behaviour', [
['Escalation','Review signs of rising tension across an exchange.','escalation'],
['Stage Chart','See when tension rose or eased during a conversation.','stage'],
['Behavioural Patterns Map','Explore recurring patterns across conversations.','patternmap'],
['Pre-toxic Patterns','Review early signals that may precede harmful exchanges.','toxic'],
['Toxicity \u00b7 Toxic Patterns','Review harmful language and repeated hostile exchanges.','toxic'],
['De-escalation','Identify replies that helped calm an exchange.','deescalation'],
['Profiles','Review communication patterns by participant.','stage'],
['Insights','See key findings across the conversations reviewed.','results'],
['Forecast','Explore how an exchange might develop.','predictive']], 'hermit'],
['Community Health', [
['Community Health','View the community overview and trends.','health'],
['Vibe Check','See the overall tone of community conversations.','health'],
['Sentiment','Compare positive, neutral and negative messages.','health'],
['Badges & Alerts','Review positive interactions and flagged exchanges.','health'],
['Heated language','Find exchanges where language became more intense.','health'],
['Empathy','See examples of acknowledgement and support.','health']], 'phantom'],
['Live', [
['Connect','Connect a supported community channel.','live'],
['Radar','Monitor live activity for signs of escalation.','live']]],
['Tools', [
['Decipher','Prepare conversations and mask personal details.','decipher'],
['Felixa Chat','Ask questions about your findings.','chat']]]];
  var CATALOGUE = [].concat.apply([], GROUPS.map(function (g) { return g[1]; }));
  var KEYS = {}; CATALOGUE.forEach(function (r) { KEYS[r[0]] = r[2]; });
  var GOALS = ['Trust & Safety', 'Gaming', 'Online community', 'Research', 'Relationships', 'Other'];
  var host = null;
  function close() { if (host) { host.remove(); host = null; document.documentElement.style.overflow = ''; } }
  function open(o) {
    close(); o = o || {};
    var trial = o.mode === 'trial', logo = o.logo || '', title = trial ? 'Free trial' : 'Request access', lead = o.lead || (trial ? 'Your 14-day trial starts now.' : '');
    host = document.createElement('div'); host.id = 'felixa-form'; var root = host.attachShadow({ mode: 'open' });
    var sheet = null; try { sheet = new CSSStyleSheet(); sheet.replaceSync(CSS + '#extra{margin-top:16px}'); } catch (e) { sheet = null; }      /* a page whose security policy forbids <style> still gets the look */
    root.innerHTML = (sheet ? '' : '<style>' + CSS + '#extra{margin-top:16px}</style>') + '<div class="layer"><div class="page">' + `<button type="button" class="back" id="ffBack">\u2190 Back</button>
<header>${o.video ? `<video id=ffVid muted loop autoplay playsinline disablepictureinpicture preload=auto poster="${logo}" aria-label=Hermit><source src="${o.video}" type="video/mp4"></video>` : `<img alt=Hermit src="${logo}">`}<div><h1>${title}</h1>${lead ? `<p>${lead}</p>` : ''}</div></header>
<form autocomplete=off id=request method=dialog>
<section><h2>Your details</h2><small>All three fields are required.</small>
<label class=field>Name <b>*</b><input name=person autocomplete=off maxlength=80 required pattern=".*\\S.*"></label>
<label class=field>Organization name <b>*</b><input name=org autocomplete=off maxlength=80 required pattern=".*\\S.*"></label>
<label class=field>E-mail address <b>*</b><input name=email autocomplete=off type=email required pattern=".+@.+\\..+"></label>
<hr><h2>What are your goals?</h2><p>Select all that apply.</p><div class=goals id=goals></div>
<label hidden id=extra>Tell us about your goal<textarea name=detail rows=3 disabled></textarea></label>
<hr><h2 id="sizeQ">How many people are in your group or community?</h2>
<div class="goals sizes" role="radiogroup" aria-labelledby="sizeQ"><label class="pick"><input type="radio" name="size" value="0\u20135">0\u20135</label><label class="pick"><input type="radio" name="size" value="6\u201320">6\u201320</label><label class="pick"><input type="radio" name="size" value="21\u2013100">21\u2013100</label><label class="pick"><input type="radio" name="size" value="101+">101+</label></div>
<label class="field" id="exact" hidden>Estimated number of people <small>Optional for larger communities</small><input disabled type="number" min="101" step="1" name="estimate" inputmode="numeric" placeholder="e.g. 1,000"></label>
<hr><h2>Admin access</h2>
<label class="field">How many people will use Hermit as admins?<input name="admins" type="number" min="0" step="1" inputmode="numeric" placeholder="e.g. 2"></label>
<label class="field">How many devices will they use in total?<input name="devices" type="number" min="0" step="1" inputmode="numeric" placeholder="e.g. 3"></label></section>
<section><div class=row><h2>Choose your features</h2><output id=count aria-live=polite></output></div><div id=list></div></section>
<footer><small role="status" id="statusText"></small><button type="submit">Send</button></footer></form>` + '</div></div>';
    document.body.appendChild(host); document.documentElement.style.overflow = 'hidden';
    var $ = function (q) { return root.querySelector(q); };
    var form = $('form'), otherText = form.elements.detail, status = $('#statusText'), other, busy = false;
    var price = function () { return 'Included'; };
    function choice(rootEl, name, value, description) {
      var l = document.createElement('label'), c = document.createElement('input'), s = document.createElement('span');
      l.className = 'pick'; c.type = 'checkbox'; c.name = name; c.value = value; s.textContent = value; l.append(c, s);
      if (description) { l.classList.add('item'); var d = document.createElement('small'), p = document.createElement('b'); d.textContent = description; s.append(d); c.checked = true; p.className = 'st'; p.textContent = price(value); c.addEventListener('change', function () { p.textContent = c.checked ? 'Included' : 'Add'; }); l.append(p); }
      rootEl.append(l); return c;
    }
    GOALS.forEach(function (g) { other = choice($('#goals'), 'goal', g); });
    GROUPS.forEach(function (g) { var h = document.createElement('h3'); var ic = o.icons && o.icons[g[2]]; if (ic) { var im = document.createElement('img'); im.src = ic; im.alt = ''; h.append(im); } h.append(document.createTextNode(g[0])); $('#list').append(h); g[1].forEach(function (pair) { choice($('#list'), 'feature', pair[0], pair[1]); }); });
    var personal = false, sec = form.querySelectorAll('section'), s1 = sec[0], kids = [].slice.call(s1.children), orgBox = form.elements.org.parentNode, mailBox = form.elements.email.parentNode, tail = kids.slice(kids.indexOf(mailBox) + 1);
    var seg = document.createElement('div'); seg.className = 'seg'; seg.innerHTML = '<button type="button" data-p="0" class="on">Organization</button><button type="button" data-p="1">Personal use</button>';
    form.insertBefore(seg, form.firstChild);
    var dob = document.createElement('label'); dob.className = 'field'; dob.hidden = true;
    dob.innerHTML = 'Date of birth <b>*</b><span class="dob"><input name="dd" placeholder="DD" inputmode="numeric" maxlength="2" autocomplete="off" aria-label="Day"><input name="mm" placeholder="MM" inputmode="numeric" maxlength="2" autocomplete="off" aria-label="Month"><input name="yy" placeholder="YYYY" inputmode="numeric" maxlength="4" autocomplete="off" aria-label="Year"></span><small id="dobNote">You must be 18 or older to use Felixa.</small>';
    mailBox.after(dob);
    var plan = document.createElement('div'); plan.className = 'plan'; plan.hidden = true; plan.innerHTML = '<b>Wizard</b><br>14 days free, then CA$6.99 a month.'; s1.append(plan);
    var ack = document.createElement('label'); ack.className = 'field'; ack.hidden = true; ack.style.cssText = 'display:flex;gap:10px;align-items:flex-start;margin-top:10px'; ack.innerHTML = '<input type="checkbox" name="ack" style="width:22px;height:22px;margin:2px 0 0;flex:none"><span>I understand that Wizard cannot recognise an emergency. When I or someone else needs urgent help, I call my local emergency number or someone I trust.</span>'; s1.append(ack);
    var cons = document.createElement('div'); cons.hidden = true; cons.style.cssText = 'display:grid;gap:10px;margin-top:10px';
    cons.innerHTML = [['terms', 'I agree to the <a href="/terms" style="color:#ffc15a" target="_blank" rel="noopener">terms</a> and the <a href="/privacy-policy" style="color:#ffc15a" target="_blank" rel="noopener">privacy policy</a>.'], ['ai', 'I understand that an AI reads my chats to make my reports. It is Claude, by Anthropic.'], ['training', 'Optional: Felixa may keep chats I choose to share, to improve Wizard. I can change this later.']].map(function (c) {
      return '<label style="display:flex;gap:10px;align-items:flex-start"><input type="checkbox" name="c_' + c[0] + '" style="width:22px;height:22px;margin:2px 0 0;flex:none"><span>' + c[1] + '</span></label>'; }).join(''); s1.append(cons);
    function adult() { var d = +form.elements.dd.value, m = +form.elements.mm.value, y = +form.elements.yy.value, n = new Date();
      if (!(d >= 1 && d <= 31 && m >= 1 && m <= 12 && y >= 1900 && y <= n.getFullYear())) { return null; }
      var b = new Date(y, m - 1, d); if (b.getFullYear() !== y || b.getMonth() !== m - 1 || b.getDate() !== d) { return null; }
      var a = n.getFullYear() - y - ((n.getMonth() < m - 1 || (n.getMonth() === m - 1 && n.getDate() < d)) ? 1 : 0); return { ok: a >= 18, iso: y + '-' + ('0' + m).slice(-2) + '-' + ('0' + d).slice(-2) }; }
    function setPersonal(on) { personal = on;
      [].forEach.call(seg.children, function (b) { b.classList.toggle('on', (b.dataset.p === '1') === on); b.classList.toggle('pers', b.dataset.p === '1' && on); });
      orgBox.hidden = on; form.elements.org.disabled = on; tail.forEach(function (e) { e.hidden = on; }); sec[1].hidden = on; dob.hidden = !on; plan.hidden = !on; ack.hidden = !on; cons.hidden = !on;
      [].forEach.call(dob.querySelectorAll('input'), function (i) { i.disabled = !on; });
      var sm = s1.querySelector('small'); if (sm) { sm.textContent = on ? 'All three fields are required.' : 'All three fields are required.'; }
      root.querySelector('.page').style.background = on ? 'radial-gradient(ellipse at 80% 0,#7a1f38,transparent 45%),#3a0f1c' : ''; if (!on) { update(); } }
    seg.onclick = function (e) { var b = e.target.closest('button'); if (b) { setPersonal(b.dataset.p === '1'); } };
    if (o.personal) { seg.style.display = 'none'; setPersonal(true); }
    var extra = $('#extra'), count = $('#count'), exact = $('#exact');
    function update() {
      if (personal) { return; }
      exact.hidden = form.elements.estimate.disabled = form.elements.namedItem('size').value !== '101+';
      extra.hidden = !other.checked; otherText.disabled = !other.checked; otherText.required = other.checked;
      otherText.setCustomValidity(other.checked && !otherText.value.trim() ? 'Please explain your goal.' : '');
      count.value = new FormData(form).getAll('feature').length + ' of ' + CATALOGUE.length + ' optional features selected';
    }
    form.oninput = update; update();
    function say(t, bad) { status.textContent = t || ''; status.className = bad ? 'bad' : ''; }
    $('#ffBack').addEventListener('click', function () { if (busy) { return; } close(); if (o.onBack) { o.onBack(); } });
    form.onsubmit = function (e) {
      e.preventDefault(); if (busy) { return; }
      if (personal) {
        var ag = adult(), note = $('#dobNote'); void note;
        if (!form.elements.person.value.trim() || !/.+@.+\..+/.test(form.elements.email.value.trim())) { say('Give your name and a valid e-mail address.', true); return; }
        if (!ag) { say('Give a valid date of birth.', true); return; }
        if (!ag.ok) { say('You must be 18 or older to use Felixa.', true); return; }
        if (!form.elements.ack.checked || !form.elements.c_terms.checked || !form.elements.c_ai.checked) { say('Tick the three boxes to continue.', true); return; }
        var nm = form.elements.person.value.trim(), pd = { name: nm, org_name: nm, email: form.elements.email.value.trim(), plan: 'personal', dob: ag.iso, disclaimer: true, consents: { terms: true, ai: true, training: form.elements.c_training.checked }, profile: { features: ['Wizard'] }, options: ['live'] };
        busy = true; var pb = $('button[type=submit]'); pb.disabled = true; say(trial ? 'Setting up your trial ...' : 'Sending ...');
        Promise.resolve(o.onSubmit ? o.onSubmit(pd) : null).then(function (r) { busy = false; pb.disabled = false; if (r && r.error) { say(r.error, true); return; } say(''); close(); if (o.onDone) { o.onDone(r, pd); } }, function () { busy = false; pb.disabled = false; say('Cannot reach Felixa. Check the connection and try again.', true); });
        return;
      }
      var fd = new FormData(form), n = function (k) { var v = fd.get(k); return v === null || v === '' ? undefined : Number(v); };
      var data = { name: String(fd.get('person') || '').trim(), org_name: String(fd.get('org') || '').trim(), email: String(fd.get('email') || '').trim(),
        profile: { goals: fd.getAll('goal'), detail: other.checked ? String(fd.get('detail') || '').trim() : undefined, size: fd.get('size') || undefined, estimate: n('estimate'), admins: n('admins'), devices: n('devices'), features: fd.getAll('feature') } };
      data.options = data.profile.features.map(function (f) { return KEYS[f]; }).filter(function (k, i, a) { return k && a.indexOf(k) === i; });
      busy = true; var btn = $('button[type=submit]'); btn.disabled = true; say(trial ? 'Setting up your trial ...' : 'Sending ...');
      Promise.resolve(o.onSubmit ? o.onSubmit(data) : null).then(function (r) {
        busy = false; btn.disabled = false;
        if (r && r.error) { say(r.error, true); return; }
        say(''); close(); if (o.onDone) { o.onDone(r, data); }
      }, function () { busy = false; btn.disabled = false; say('Cannot reach Felixa. Check the connection and try again.', true); });
    };
    if (sheet) { root.adoptedStyleSheets = [sheet]; }
    var vid = $('#ffVid'); if (vid && vid.play) { var pp = vid.play(); if (pp && pp.catch) { pp.catch(function () {}); } }
    var first = form.elements.person; if (first) { first.focus({ preventScroll: true }); }
    return { close: close };
  }
  window.FelixaForm = { open: open, close: close };
})();
