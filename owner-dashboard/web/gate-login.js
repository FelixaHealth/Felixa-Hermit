(function () {
  var $ = function (id) { return document.getElementById(id); }, msg = $('msg');
  function say(t, ok) { msg.className = ok ? 'ok' : ''; msg.textContent = t || ''; }
  function post(url, body) {
    return fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'same-origin' })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); });
  }
  function show(which) { ['f', 'fa', 'fo', 'fc'].forEach(function (k) { $(k).hidden = k !== which; }); $('offer').hidden = true; say(''); $('lead').textContent = which === 'fo' ? 'Forgot password' : which === 'fc' ? 'Passcode' : 'Welcome'; }
  function run(btn, fn) { btn.disabled = true; say(''); fn().catch(function () { say('Could not reach the server. Try again.'); }).then(function () { btn.disabled = false; }); }
  function done(a) { if (a[0].ok) { signedInAgain(); location.replace('/'); return true; } say(a[1].message || a[1].error || 'That did not work. Try again.'); return false; }

  // 0. a device that already holds a licence signs in with it, without a code. Not after Logout (a button then offers it), and not twice within a minute if the cookie was not taken.
  function licence() { try { var t = JSON.parse(localStorage.getItem('hermit.license') || '{}').token; return typeof t === 'string' ? t : ''; } catch (e) { return ''; } }
  function signedInAgain() { document.cookie = 'hg_out=; Path=/; Max-Age=0'; }
  function byLicence() {
    return fetch('/api/gate/licence', { method: 'POST', headers: { Authorization: 'Bearer ' + licence() }, credentials: 'same-origin' }).then(function (r) {
      if (r.ok) { signedInAgain(); location.replace('/'); return true; }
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

  $('toAccount').onclick = function () { show('fa'); $('email').focus(); };
  $('toCode').onclick = function () { show('f'); $('code').focus(); };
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
    ['f', 'fa', 'fo', 'fc'].forEach(function (k) { $(k).hidden = true; }); $('offer').hidden = false; $('lead').textContent = 'Welcome'; say('');
    $('offerLater').onclick = function () { try { localStorage.setItem('hermit.face.later', String(Date.now() + 7 * 864e5)); } catch (e) { /* private mode */ } location.replace('/'); };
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
          mark(); say('Done. Next time press Sign in with a passkey.', true); setTimeout(function () { location.replace('/'); }, 1400);
        });
      }, function (e) {
        if (e && e.name === 'InvalidStateError') { mark(); location.replace('/'); return; }          // this device already holds a passkey for the account
        say('Face ID was cancelled or is not set up on this device. Press Set up to try again, or Not now.');
      });
    });
  }
  if (location.hash === '#account') show('fa');       // the link at the end of an invitation opens the account form

  // Install: the app can be put on the home screen before anyone has a code. Opened later, it asks for the code (or an account) first.
  var standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(function () {});
  if (!standalone) {
    var later = null;
    window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); later = e; $('inst').hidden = false; $('install').hidden = false; });
    $('install').onclick = function () { if (!later) return; later.prompt(); later.userChoice.then(function () { later = null; $('inst').hidden = true; }); };
    window.addEventListener('appinstalled', function () { $('inst').hidden = true; });
    if (/iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream) { $('inst').hidden = false; $('install').hidden = true; $('iosHint').hidden = false; }
  }
})();
