(function () {
  var $ = function (id) { return document.getElementById(id); }, msg = $('msg');
  function say(t, ok) { msg.className = ok ? 'ok' : ''; msg.textContent = t || ''; }
  function post(url, body) {
    return fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'same-origin' })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); });
  }
  function show(which) { ['f', 'fa', 'fo', 'fc'].forEach(function (k) { $(k).hidden = k !== which; }); say(''); $('lead').textContent = which === 'fo' ? 'Forgot password' : which === 'fc' ? 'Passcode' : 'Welcome'; }
  function run(btn, fn) { btn.disabled = true; say(''); fn().catch(function () { say('Could not reach the server. Try again.'); }).then(function () { btn.disabled = false; }); }
  function done(a) { if (a[0].ok) { location.replace('/'); return true; } say(a[1].message || a[1].error || 'That did not work. Try again.'); return false; }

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
  // 2. an account: e-mail and password, then the passcode of the authenticator app
  var ticket = '', remember = true;
  $('fa').addEventListener('submit', function (e) {
    e.preventDefault();
    if (!$('email').value.trim() || !$('pw').value) { say('Type your e-mail and password.'); return; }
    run($('goa'), function () {
      return post('/api/gate/signin', { email: $('email').value.trim(), password: $('pw').value, remember: $('keep2').checked }).then(function (a) {
        if (a[0].ok && a[1].step === 'code') { ticket = a[1].ticket; remember = $('keep2').checked; $('pw').value = ''; show('fc'); $('passcode').value = ''; $('passcode').focus(); return; }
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
  // 4. a passkey (Face ID, Touch ID, Windows Hello): the same one as in Master
  var enc = function (b) { return btoa(String.fromCharCode.apply(null, new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };
  var dec = function (s) { return Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/')), function (c) { return c.charCodeAt(0); }); };
  var cond = null;
  function passkey(conditional) {
    return post('/api/gate/passkey/options', {}).then(function (a) {
      var o = a[1]; if (!a[0].ok) throw new Error(o.error || 'Passkeys are not available.');
      var opts = { publicKey: { challenge: dec(o.challenge), rpId: o.rpId, userVerification: 'required', timeout: o.timeout } };
      if (conditional) { opts.mediation = 'conditional'; cond = new AbortController(); opts.signal = cond.signal; }
      return navigator.credentials.get(opts).then(function (cred) {
        if (!cred) return false; var r = cred.response;
        return post('/api/gate/passkey', { ticket: o.ticket, id: cred.id, clientDataJSON: enc(r.clientDataJSON), authenticatorData: enc(r.authenticatorData), signature: enc(r.signature), remember: $('keep2').checked }).then(done);
      }, function () { if (!conditional) say('No passkey was used. If this device has none yet, sign in with your e-mail and password first.'); return false; });
    });
  }
  if (window.PublicKeyCredential) {
    fetch('/api/gate/passkey/available').then(function (r) { return r.json(); }).then(function (j) {
      if (!j.enabled) return;
      $('face').hidden = false;
      $('face').onclick = function () { if (cond) cond.abort(); run($('face'), function () { return passkey(false); }); };
      if (PublicKeyCredential.isConditionalMediationAvailable) PublicKeyCredential.isConditionalMediationAvailable().then(function (y) { if (y) passkey(true).catch(function () {}); });
    }).catch(function () {});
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
