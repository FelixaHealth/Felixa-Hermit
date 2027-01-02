(function () {
  var $ = function (id) { return document.getElementById(id); }, msg = $('msg');
  function say(t, ok) { msg.className = ok ? 'ok' : ''; msg.textContent = t || ''; }
  function post(url, body) {
    return fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'same-origin' })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); });
  }
  var LEAD = { fa: 'Sign in', f: 'Access code', fo: 'Forgot password', fc: 'Passcode', ft: 'Enter your code', fl: 'Create account', fw: 'Request access' }, canTrial = false, canAsk = false, poll = 0;
  function show(which) {
    ['f', 'fa', 'fo', 'fc', 'ft', 'fl', 'fw'].forEach(function (k) { $(k).hidden = k !== which; }); $('offer').hidden = true; say(''); $('lead').textContent = LEAD[which] || 'Welcome';
    document.documentElement.classList.toggle('mk', which === 'fl'); if (which === 'fl') loadWording(); $('lead').title = which === 'fl' ? 'Use at least 12 characters.' : '';
    if (which !== 'fw') { clearInterval(poll); poll = 0; }
    extras();
  }
  function extras() {                                        // the trial, "Request access" and "Use a code" sit under the two sign-in forms only
    var first = !$('f').hidden || !$('fa').hidden;
    $('trial').hidden = !(canTrial && first); $('more').hidden = !(canAsk && first);
  }
  function run(btn, fn) { btn.disabled = true; say(''); fn().catch(function () { say('Could not reach the server. Try again.'); }).then(function () { btn.disabled = false; }); }
  var HOME = /^\/wizard\//.test(location.pathname) ? '/wizard/' : '/';              // each door leads back to its own app
  function done(a) { if (a[0].ok) { signedInAgain(); location.replace(HOME); return true; } say(a[1].message || a[1].error || 'That did not work. Try again.'); return false; }

  // 0. a device that already holds a licence signs in with it, without a code. Not after Logout (a button then offers it), and not twice within a minute if the cookie was not taken.
  function licence() { try { var t = JSON.parse(localStorage.getItem('hermit.license') || '{}').token; return typeof t === 'string' ? t : ''; } catch (e) { return ''; } }
  function signedInAgain() { document.cookie = 'hg_out=; Path=/; Max-Age=0'; }
  function byLicence() {
    return fetch('/api/gate/licence', { method: 'POST', headers: { Authorization: 'Bearer ' + licence() }, credentials: 'same-origin' }).then(function (r) {
      if (r.ok) { signedInAgain(); location.replace(HOME); return true; }
      return r.json().catch(function () { return {}; }).then(function (j) { say(r.status === 403 ? j.message || '' : ''); return false; });
    }, function () { say(''); return false; });
  }
  if (licence() && location.hash !== '#account') {
    var last = 0; try { last = Number(sessionStorage.getItem('hermit.bylic') || 0); } catch (e) { /* private mode */ }
    if (!/(^|; )hg_out=1/.test(document.cookie) && Date.now() - last > 60000) {
      try { sessionStorage.setItem('hermit.bylic', String(Date.now())); } catch (e) { /* private mode */ }
      say('Signing you in…', true); byLicence();
    } else { $('bylic').hidden = false; $('bylic').onclick = function () { run($('bylic'), byLicence); }; }
  }

  // Wizard opens on the code: one box, and the phone stays signed in (no choice to make)
  if (HOME === '/wizard/') { document.documentElement.classList.add('wzdoor'); LEAD.f = 'Sign in'; if (location.hash !== '#account') show('f'); }

  // the cursor waits in the code box only where there is a mouse: on a phone a focused box opens the keyboard over the buttons under it
  if (!$('f').hidden && window.matchMedia('(hover: hover) and (pointer: fine)').matches) $('code').focus();

  // a device that knows the e-mail shows it locked, with the passkey first
  function who() { try { localStorage.removeItem('hermit.email'); } catch (e) { /* private mode */ } return ''; }
  function knownOn(on) { $('fa').classList.toggle('back', on); $('who').hidden = !on; $('email').hidden = on; if (on) { $('whoMail').textContent = who(); $('email').value = who(); } $('lead').textContent = 'Sign in'; }
  if (who()) knownOn(true);
  $('notyou').onclick = function () { try { localStorage.removeItem('hermit.email'); } catch (e) { /* private mode */ } $('email').value = ''; knownOn(false); $('email').focus(); };
  $('eye').onclick = function () { var t = $('pw').type === 'password'; $('pw').type = t ? 'text' : 'password'; this.setAttribute('aria-label', t ? 'Hide password' : 'Show password'); this.title = t ? 'Hide password' : 'Show password'; };
  $('toAccount').onclick = function () { show('fa'); $('email').focus(); };
  $('toCode').onclick = function () { show('f'); $('code').focus(); };
  $('lead').onclick = function () { if (!$('fl').hidden) say('Use at least 12 characters.', true); };
  $('teye').onclick = function () { var t = $('tpw').type === 'password'; $('tpw').type = t ? 'text' : 'password'; this.setAttribute('aria-label', t ? 'Hide password' : 'Show password'); this.title = t ? 'Hide password' : 'Show password'; };
  $('tpw').addEventListener('input', function () { $('tbar').style.setProperty('--w', Math.min(100, this.value.length / 12 * 100) + '%'); });
  $('forgot').onclick = function () { show('fo'); $('femail').value = $('email').value; $('femail').focus(); };
  $('back').onclick = function () { show('fa'); };

  // 1. the access code
  $('f').addEventListener('submit', function (e) {
    e.preventDefault();
    if (!$('code').value.trim()) { say('Type the code first.'); return; }
    run($('go'), function () { return post('/api/gate/login', { code: $('code').value, remember: $('keep').checked }).then(function (a) { if (!done(a)) $('code').select(); }); });
  });
  // 2. an account: e-mail and password, then the passcode of the authenticator app. Right after a password that needs no passcode, a device that has no passkey yet is offered a passkey (see 5).
  var ticket = '', remember = true;
  $('fa').addEventListener('submit', function (e) {
    e.preventDefault();
    if (!$('email').value.trim() || !$('pw').value) { say('Type your e-mail and password.'); return; }
    run($('goa'), function () {
      return post('/api/gate/signin', { email: $('email').value.trim(), password: $('pw').value, remember: $('keep2').checked }).then(function (a) {
        if (a[0].ok && a[1].step === 'code') { ticket = a[1].ticket; remember = $('keep2').checked; $('pw').value = ''; show('fc'); $('passcode').value = ''; $('passcode').focus(); return; }
        if (a[0].ok && a[1].enrol && offerWanted()) { offer(a[1].enrol); return; }
        
        done(a);
      });
    });
  });
  $('fc').addEventListener('submit', function (e) {
    e.preventDefault();
    if (!$('passcode').value.trim()) { say('Type the passcode first.'); return; }
    run($('goc'), function () {
      return post('/api/gate/signin/code', { ticket: ticket, code: $('passcode').value.replace(/\s+/g, ''), remember: remember }).then(function (a) {
        if (done(a)) return;
        if (a[1].code === 'again') { show('fa'); say(a[1].message); } else $('passcode').select();
      });
    });
  });
  $('backc').onclick = function () { show('fa'); $('email').focus(); };
  // 3. a link to choose a new password
  $('fo').addEventListener('submit', function (e) {
    e.preventDefault();
    run(e.submitter, function () {
      return post('/api/gate/forgot', { email: $('femail').value.trim() }).then(function (a) {
        show('fa'); say(a[1].mail ? 'If that address has an account, a reset link is on its way. It works once, for 2 hours.' : 'E-mail is not set up yet, so no link can be sent. Ask your admin for a reset link.', true);
      });
    });
  });
  // 4. a passkey (Face ID, Touch ID, Windows Hello): the same one as in Master. The button is on the access code screen and on the account screen.
  var enc = function (b) { return btoa(String.fromCharCode.apply(null, new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };
  var dec = function (s) { return Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), function (c) { return c.charCodeAt(0); }); };
  var cond = null;
  function keepOn() { return ($('f').hidden ? $('keep2') : $('keep')).checked; }
  function mark() { try { localStorage.setItem('hermit.face', '1'); } catch (e) { /* private mode */ } }
  function passkey(conditional) {
    return post('/api/gate/passkey/options', {}).then(function (a) {
      var o = a[1]; if (!a[0].ok) { if (!conditional) say(o.error || 'Passkeys are not available.'); return false; }
      var opts = { publicKey: { challenge: dec(o.challenge), rpId: o.rpId, userVerification: 'required', timeout: o.timeout } };
      if (conditional) { opts.mediation = 'conditional'; cond = new AbortController(); opts.signal = cond.signal; }
      return navigator.credentials.get(opts).then(function (cred) {
        if (!cred) return false; var r = cred.response;
        return post('/api/gate/passkey', { ticket: o.ticket, id: cred.id, clientDataJSON: enc(r.clientDataJSON), authenticatorData: enc(r.authenticatorData), signature: enc(r.signature), remember: keepOn() }).then(function (b) { if (b[0].ok) mark(); return done(b); });
      }, function () { if (!conditional) say('No passkey was used. If this device has none yet, sign in with your e-mail and password first.'); return false; });
    });
  }
  if (window.PublicKeyCredential) {
    fetch('/api/gate/passkey/available').then(function (r) { return r.json(); }).then(function (j) {
      if (!j.enabled) return;
      [].forEach.call(document.querySelectorAll('.face'), function (b) {
        b.hidden = false;
        b.onclick = function () { if (cond) cond.abort(); run(b, function () { return passkey(false); }); };
      });
      if (PublicKeyCredential.isConditionalMediationAvailable) PublicKeyCredential.isConditionalMediationAvailable().then(function (y) { if (y) passkey(true).catch(function () {}); });
    }).catch(function () {});
  }

  // 5. adding a passkey: offered once the password has been typed, on a device that can do it and has none yet. "Not now" asks again in a week.
  function offerWanted() {
    try { return !!window.PublicKeyCredential && localStorage.getItem('hermit.face') !== '1' && Date.now() >= Number(localStorage.getItem('hermit.face.later') || 0); } catch (e) { return false; }
  }
  function offer(enrol) {
    if (cond) cond.abort();                                                                   // only one passkey request can wait at a time
    ['f', 'fa', 'fo', 'fc'].forEach(function (k) { $(k).hidden = true; }); extras(); $('offer').hidden = false; $('lead').textContent = 'Welcome'; say('');
    $('offerLater').onclick = function () { try { localStorage.setItem('hermit.face.later', String(Date.now() + 7 * 864e5)); } catch (e) { /* private mode */ } location.replace(HOME); };
    $('offerGo').onclick = function () { run($('offerGo'), function () { return setUp(enrol); }); };
  }
  function label() { var ua = navigator.userAgent; return /iPhone|iPad/.test(ua) ? 'iPhone or iPad' : /Android/.test(ua) ? 'Android phone' : /Mac/.test(ua) ? 'Mac' : /Windows/.test(ua) ? 'Windows PC' : 'This device'; }
  function setUp(enrol) {
    return post('/api/gate/passkey/register/options', { enrol: enrol }).then(function (a) {
      var o = a[1]; if (!a[0].ok) { say(o.error || 'Passkeys are not available.'); return; }
      var pk = { challenge: dec(o.challenge), rp: o.rp, user: { id: dec(o.user.id), name: o.user.name, displayName: o.user.displayName }, pubKeyCredParams: o.pubKeyCredParams, timeout: o.timeout, attestation: 'none',
                 authenticatorSelection: o.authenticatorSelection, excludeCredentials: o.excludeCredentials.map(function (c) { return { type: 'public-key', id: dec(c.id) }; }) };
      return navigator.credentials.create({ publicKey: pk }).then(function (cred) {
        var r = cred.response;
        return post('/api/gate/passkey/register', { ticket: o.ticket, id: cred.id, clientDataJSON: enc(r.clientDataJSON), attestationObject: enc(r.attestationObject), label: label() }).then(function (b) {
          if (!b[0].ok) { say(b[1].error || 'That did not work. Try again.'); return; }
          mark(); say('Done. Next time press Sign in with a passkey.', true); setTimeout(function () { location.replace(HOME); }, 1400);
        });
      }, function (e) {
        if (e && e.name === 'InvalidStateError') { mark(); location.replace(HOME); return; }          // this device already holds a passkey for the account
        say('Face ID was cancelled or is not set up on this device. Press Set up to try again, or Not now.');
      });
    });
  }
  if (location.hash === '#account') show('fa');       // the link at the end of an invitation opens the account form

  // 6. the free trial and "Request access": the same steps as the app on the website (Master's licence routes, asked through this address).
  //    Trial: sign up, type the code, choose a password, and in. Request: send it, wait for the Felixa team, type the code, and in.
  var days = 0, mail = '', token = '', joining = false;
  // a sign-up waiting for its code is remembered, so a reload (after a look in the e-mail) comes back to the code and does not strand the person
  function waiting(v) {
    try {
      if (v === undefined) { var w = JSON.parse(localStorage.getItem('hermit.trial') || 'null'); return w && Date.now() - w.at < 864e5 ? w : null; }
      if (v) localStorage.setItem('hermit.trial', JSON.stringify({ mail: v.mail, code: v.code, at: Date.now() })); else localStorage.removeItem('hermit.trial');
    } catch (e) { /* private mode */ }
    return null;
  }
  function askCode(w) {                                      // the code step: filled in when it was shown here, else to be typed from the e-mail
    joining = false; mail = w.mail; show('ft'); $('tcode').value = w.code || '';
    say(w.code ? 'Your code is ready. Press Activate to start your trial.' : 'We sent a code to ' + mail + '. Write it here and press Activate.', true);
    (w.code ? $('got') : $('tcode')).focus();
  }
  function lic(path, body, bearer) {
    var head = body ? { 'Content-Type': 'application/json' } : {}; if (bearer) head.Authorization = 'Bearer ' + bearer;
    return fetch('/api/license/' + path, { method: body ? 'POST' : 'GET', headers: head, body: body ? JSON.stringify(body) : undefined, credentials: 'same-origin' })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); });
  }
  lic('config').then(function (a) {
    if (!a[0].ok || !a[1].enabled) return;
    canAsk = true; canTrial = a[1].self_signup !== false; days = +a[1].trial_days > 0 ? +a[1].trial_days : 0;
    $('trial').textContent = 'Start free trial';
    extras();
    if (canTrial && /[?&]trial=1(&|$)/.test(location.search) && !licence() && !waiting() && !request && !$('f').hidden) $('trial').click();      // came from the website's "Free Trial" button
  }).catch(function () {});
  function region() { try { return /^America\//.test(Intl.DateTimeFormat().resolvedOptions().timeZone || '') ? 'US' : 'EU'; } catch (e) { return 'EU'; } }
  function withForm(fn) {                                    // the form is the one the app on the website uses
    if (window.FelixaForm) { fn(); return; }
    var s = document.createElement('script'); s.src = "/icons/felixa-form.js?v=4"; s.onload = fn; s.onerror = function () { say('The form did not load. Check the connection and try again.'); }; document.head.appendChild(s);      // (double quotes: the website's pass-through moves "/icons/ under its own path)
  }
  $('trial').onclick = function () {
    if (cond) cond.abort(); say('');
    withForm(function () {
      window.FelixaForm.open({ personal: /^\/wizard\//.test(location.pathname), mode: 'trial', logo: "/icons/felixa-infinity-poster.webp", video: "/icons/felixa-infinity.mp4", icons: { hermit: "/icons/hermit-form-logo.png", phantom: "/icons/phantom-form-logo.png" },
        lead: days ? 'Your ' + days + '-day trial starts now.' : 'Your trial starts now.',
        onBack: function () { show('f'); },
        onSubmit: function (d) {
          return lic('signup', { org_name: d.org_name, contact_name: d.name, contact_email: d.email, region: region(), want_code: true, profile: d.profile, options: d.options, plan: d.plan, dob: d.dob, disclaimer: d.disclaimer, consents: d.consents }).then(function (a) {
            var s = a[0].status, j = a[1]; if (s === 201 && (j.code || j.mailed)) return { j: j };
            return { error: s === 409 ? 'That e-mail already has an organisation. Go back and sign in instead.' : j.error === 'self_signup_off' ? 'Free trials are switched off.' : s === 429 ? 'Too many tries. Wait a little and try again.' : s === 400 ? 'The Felixa team did not accept these details. Check them.' : 'That did not work (error ' + s + ').' };
          });
        },
        onDone: function (r, d) {
          var j = (r && r.j) || {}, w = { mail: d.email, code: j.code ? String(j.code) : '' }; waiting(w); askCode(w);
        } });
    });
  };
  $('backt').onclick = function () { waiting(null); show('f'); $('code').focus(); };

  // a sent request is kept where the app on the website keeps it, so one sent there is found here too
  function kept() { try { return JSON.parse(localStorage.getItem('hermit.license') || '{}') || {}; } catch (e) { return {}; } }
  function asked(v) {
    var all = kept(); if (v === undefined) return all.req && all.req.id ? all.req : null;
    if (v) all.req = v; else delete all.req;
    try { localStorage.setItem('hermit.license', JSON.stringify(all)); } catch (e) { /* private mode: this page still waits */ }
    return v;
  }
  var request = asked();
  function labelAsk() { $('ask').textContent = request ? 'Check your request' : 'Request access'; }
  labelAsk();
  function forget() { request = null; asked(null); labelAsk(); }
  function enterCode(code, note) {                           // a code for an organisation that exists already: no password step, as in the app on the website
    show('ft'); joining = true; $('tcode').value = code || ''; say(note || '', true); (code ? $('got') : $('tcode')).focus();
  }
  function check(manual) {
    if (!request) return; if (manual) say('Checking…', true);
    lic('request/' + encodeURIComponent(request.id) + '?secret=' + encodeURIComponent(request.secret || '')).then(function (a) {
      if ($('fw').hidden || !request) return;
      var r = a[0], j = a[1];
      if (r.ok && j.status === 'approved' && j.code) { enterCode(String(j.code), 'Approved. Your code is filled in. Press Activate to join.'); return; }
      if (r.ok && j.status === 'approved') { forget(); enterCode('', 'Your request was approved. Write the code from the e-mail.'); return; }
      if (r.ok && j.status === 'denied') { forget(); show('f'); say('The Felixa team did not approve this request.'); return; }
      if (r.status === 404) { forget(); show('f'); say('That request is no longer known. You can send a new one.'); return; }
      if (manual) say(r.ok ? 'Still waiting for the Felixa team.' : 'That did not work (error ' + r.status + ').', r.ok);
    }, function () { if (manual) say('Cannot reach Felixa. Check the connection.'); });
  }
  function waitView() {
    show('fw'); $('wtext').textContent = 'Your request was sent' + (request.email ? ' for ' + request.email : '') + '. Waiting for the Felixa team to approve it. You can leave this page open or come back later.';
    $('wcancel').textContent = 'Cancel the request';
    poll = setInterval(function () { if (!document.hidden) check(false); }, 8000); check(false);
  }
  $('ask').onclick = function () {
    if (cond) cond.abort(); say('');
    if (request) { waitView(); return; }
    withForm(function () {
      var sent = null;
      window.FelixaForm.open({ personal: /^\/wizard\//.test(location.pathname), mode: 'access', logo: "/icons/felixa-infinity-poster.webp", video: "/icons/felixa-infinity.mp4", icons: { hermit: "/icons/hermit-form-logo.png", phantom: "/icons/phantom-form-logo.png" },
        onBack: function () { show('f'); },
        onSubmit: function (d) {
          return lic('request', { name: d.name, email: d.email, org_name: d.org_name, profile: d.profile, options: d.options, plan: d.plan, dob: d.dob, disclaimer: d.disclaimer, consents: d.consents }).then(function (a) {
            var s = a[0].status, j = a[1]; if (s === 201 && j.request_id) { sent = { id: j.request_id, secret: j.poll_secret, email: d.email }; return { ok: true }; }
            return { error: s === 429 ? 'Too many requests. Wait a little and try again.' : s === 400 ? 'The Felixa team did not accept these details.' : 'That did not work (error ' + s + ').' };
          });
        },
        onDone: function () { request = sent; asked(sent); labelAsk(); waitView(); } });
    });
  };
  $('usecode').onclick = function () { if (cond) cond.abort(); enterCode('', ''); };
  $('fw').addEventListener('submit', function (e) { e.preventDefault(); check(true); });
  $('wcancel').onclick = function () {                       // asked twice, so one stray tap does not drop a request
    if ($('wcancel').textContent !== 'Yes, cancel it') { $('wcancel').textContent = 'Yes, cancel it'; say('Cancel your request? You can send a new one later.'); return; }
    forget(); show('f'); say('Request cancelled.', true);
  };
  $('backw').onclick = function () { show('f'); $('code').focus(); };
  if (!licence() && location.hash !== '#account') { if (waiting()) askCode(waiting()); else if (request) waitView(); else if (/[?&]join=1(&|$)/.test(location.search)) enterCode('', 'Write the code from the e-mail.'); }
  $('ft').addEventListener('submit', function (e) {
    e.preventDefault();
    var code = $('tcode').value.replace(/\s+/g, ''); if (!code) { say('Write the code.'); return; }
    run($('got'), function () {
      return lic('activate', /^\/wizard\//.test(location.pathname) ? { code: code, door: 'wizard' } : { code: code }).then(function (a) {
        var s = a[0].status, j = a[1];
        if (!a[0].ok || !j.token) { say(s === 404 ? 'That code is not valid, or it is used up. Activation codes have 12 letters and numbers.' : s === 429 ? 'Too many tries. Wait an hour, then try again.' : 'That did not work (error ' + s + ').'); return; }
        token = j.token; try { localStorage.setItem('hermit.license', JSON.stringify({ org_id: j.org_id, token: token, checked: 0 })); } catch (e2) { /* private mode: the password below still signs in */ }
        waiting(null); request = null; labelAsk(); signedInAgain();
        if (j.first_login) { mail = j.first_login; joining = false; say(''); }      // a new VIP account: a password next, to sign in with later
        if (joining) return enterWithToken();
        show('fl'); $('temail').value = mail; $('tpw').focus();
      });
    });
  });
  function enterWithToken() {
    return fetch('/api/gate/licence', { method: 'POST', headers: { Authorization: 'Bearer ' + token }, credentials: 'same-origin' }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { if (!done([r, j])) $('skip').hidden = false; });   // refused (an ended or locked licence): the message says why
    });
  }
  // The agreement on Create account: its words come from the server (the same text as the accept screen) and are recorded when the account is created.
  var wording = null;
  function agree() { return Array.prototype.slice.call(document.querySelectorAll('#agree input:not([data-optional]):not(.allbox)')); }
  function ready() { var on = agree().every(function (c) { return c.checked; }), a = document.querySelector('#agree .all input'); if (a) a.checked = on && !!document.querySelector('#agree input[data-optional]:checked'); $('gol').disabled = !!(wording && wording.active && !on); }
  function loadWording() {
    if (wording) return;
    fetch('/api/gate/terms-text', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : { active: false }; }).then(function (w) {
      wording = w; if (!w.active) return;
      var all = document.createElement('label'), ab = document.createElement('input'), at = document.createElement('span');
      all.className = 'ck all'; ab.type = 'checkbox'; ab.className = 'allbox'; at.textContent = 'Tick all';
      ab.addEventListener('change', function () { Array.prototype.slice.call(document.querySelectorAll('#agree input:not(.allbox)')).forEach(function (c) { c.checked = ab.checked; }); ready(); });
      all.appendChild(ab); all.appendChild(at); $('agree').appendChild(all);
      var rows = w.boxes.map(function (b) { return [b.key, b.text, b.url, false]; });
      if (w.training) rows.push(['training', w.training.text, w.training.url, true]);
      rows.forEach(function (r) {
        var l = document.createElement('label'), c = document.createElement('input'), t = document.createElement('span');
        l.className = 'ck'; c.type = 'checkbox'; c.name = r[0]; if (r[3]) c.setAttribute('data-optional', ''); c.addEventListener('change', ready);
        t.textContent = r[1]; l.appendChild(c); l.appendChild(t);
        var a = document.createElement('a'); a.href = r[2]; a.target = '_blank'; a.rel = 'noopener'; a.title = 'Read'; a.textContent = '\u2197'; a.className = 'rd'; l.appendChild(a);
        $('agree').appendChild(l);
      });
      Array.prototype.slice.call(document.querySelectorAll('#agree input')).forEach(function (c) { c.checked = true; });
      $('aboutT').hidden = false; $('aboutT').title = w.notes.join(' ');
      ready();
    }).catch(function () {});
  }
  function acceptTerms() {
    if (!wording || !wording.active) return Promise.resolve(true);
    var boxes = {}; agree().forEach(function (c) { boxes[c.name] = c.checked; });
    var opt = document.querySelector('#agree input[data-optional]');
    return fetch('/api/terms', { credentials: 'same-origin', cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : { needed: false }; }).then(function (s) {
      if (!s.needed) return true;
      var share = opt && opt.checked && s.training ? s.training.hash : '';
      return fetch('/api/terms', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ boxes: boxes, email: '', training: share, sharing: false }) })
        .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) {
          if (!r.ok) { say(j.message || j.error || 'Something went wrong. Try again.'); return false; }
          if (share && j.training) { try { localStorage.setItem('hermit.contrib', JSON.stringify({ answer: 'yes', install_id: j.training.install_id, token: j.training.token, terms_version: j.training.version })); } catch (e) {} }
          else if (opt) { try { if (!localStorage.getItem('hermit.contrib')) localStorage.setItem('hermit.contrib', JSON.stringify({ answer: 'no' })); } catch (e) {} }
          return true;
        }); });
    });
  }
  $('fl').addEventListener('submit', function (e) {
    e.preventDefault();
    var pw = $('tpw').value; if (pw.length < 12) { say('Use a password of at least 12 characters.'); return; }
    if (wording && wording.active && !agree().every(function (c) { return c.checked; })) { say('Tick the three boxes to continue.'); return; }
    run($('gol'), function () {
      return lic('member/setup', { product: 'hermit', password: pw }, token).then(function (a) {
        if (a[0].ok && a[1].ok) {
          $('tpw').value = '';
          return fetch('/api/gate/licence', { method: 'POST', headers: { Authorization: 'Bearer ' + token }, credentials: 'same-origin' }).then(function (r) {
            return r.json().catch(function () { return {}; }).then(function (j) {
              if (!r.ok) { if (!done([r, j])) $('skip').hidden = false; return; }
              return acceptTerms().then(function (ok) { if (ok) done([r, j]); else $('skip').hidden = false; });
            });
          });
        }
        say(a[1].message || a[1].error || 'The login could not be saved.'); if (a[0].status === 409) $('skip').hidden = false;
      });
    });
  });
  $('skip').onclick = function () { run($('skip'), enterWithToken); };

  // Install: the app can be put on the home screen before anyone has a code. Opened later, it asks for the code (or an account) first.
  var standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  if (/^\/vip\//.test(location.pathname)) {                                                  // Felixa VIP's own address: its name, e-mail first, and the way to buy it (no Hermit trial)
    document.documentElement.classList.add('vipdoor');
    var mark = document.createElement('p'); mark.className = 'vipmark'; mark.textContent = 'Felixa VIP'; $('lead').parentNode.insertBefore(mark, $('lead'));
    if (!location.hash && !/[?&]join=1(&|$)/.test(location.search) && !$('f').hidden && !licence()) show('fa');
    fetch('/master/api/license/vip').then(function (r) { return r.ok ? r.json() : null; }).then(function (v) {
      if (!v || !v.on_sale || $('getvip')) return;
      var a = document.createElement('a'); a.id = 'getvip'; a.href = '/master/api/stripe/vip'; a.textContent = 'Get VIP \u00b7 ' + v.price + ' a month'; $('msg').parentNode.insertBefore(a, $('msg'));
    }, function () {});
  }
  if (/^\/wizard\//.test(location.pathname)) {                                               // Wizard's own address: its name, the access code first, personal use only
    document.documentElement.classList.add('wizdoor');
    var wm = document.createElement('p'); wm.className = 'wizmark'; wm.textContent = 'Wizard'; $('lead').parentNode.insertBefore(wm, $('lead'));
  }
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(function () {});
  if (!standalone) {
    var later = null;
    window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); later = e; $('inst').hidden = false; $('install').hidden = false; });
    $('install').onclick = function () { if (!later) return; later.prompt(); later.userChoice.then(function () { later = null; $('inst').hidden = true; }); };
    window.addEventListener('appinstalled', function () { $('inst').hidden = true; });
    if (/iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream) { $('inst').hidden = false; $('install').hidden = true; $('iosHint').hidden = false; }
  }
})();

/* welcome: shown once per visit before the sign-in */
(function () {
  var w = document.getElementById('wl'), go = document.getElementById('wl-go'), F = document.getElementById('wl-film'); if (!w || !go) return;
  var seen = /^\/wizard\//.test(location.pathname); try { seen = seen || sessionStorage.getItem('hermit-welcomed') === '1'; } catch (e) { /* private mode */ }
  if (seen || /[#?&](code|join)\b/.test(location.href)) return;
  w.hidden = false; document.documentElement.style.overflow = 'hidden';
  var A = 5, B = 19;
  function roll() { try { F.muted = true; if (F.preload !== 'auto') { F.preload = 'auto'; F.load(); } var q = F.play(); if (q && q.catch) q.catch(function () {}); } catch (e) { /* no film: the picture stays */ } }
  F.addEventListener('playing', function () { w.classList.add('moving'); });
  F.addEventListener('timeupdate', function () { if (F.currentTime >= B - 0.05) { F.currentTime = A; } });
  F.addEventListener('ended', function () { F.currentTime = A; roll(); });
  roll();
  go.addEventListener('click', function () {
    try { sessionStorage.setItem('hermit-welcomed', '1'); } catch (e) { /* private mode */ }
    w.classList.add('out'); document.documentElement.style.overflow = '';
    setTimeout(function () { w.hidden = true; try { F.pause(); } catch (e) { /* ignore */ } }, 460);
  });
})();
