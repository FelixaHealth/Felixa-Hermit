(function () {
  var $ = function (id) { return document.getElementById(id); }, msg = $('msg');
  var token = new URLSearchParams(location.search).get('token') || '';
  function say(t, ok) { msg.className = ok ? 'ok' : ''; msg.textContent = t || ''; }
  function post(url, body) {
    return fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'same-origin' })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); });
  }
  // 1. who the invitation is for
  fetch('/api/gate/invite/' + encodeURIComponent(token), { credentials: 'same-origin' })
    .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return [r, j]; }); })
    .then(function (a) {
      if (!a[0].ok) { say(a[1].message || 'This invitation is not valid any more.'); return; }
      $('lead').textContent = 'Join ' + a[1].organization;
      $('who').textContent = a[1].email;
      $('email').value = a[1].email;
      $('rule').textContent = 'At least ' + a[1].min_password + ' characters.';
      $('f').hidden = false; $('pw').focus();
    })
    .catch(function () { say('Could not reach the server. Try again.'); });
  // 2. a password, then the key for the authenticator app
  $('f').addEventListener('submit', function (e) {
    e.preventDefault(); say('');
    if (!$('pw').value) { say('Choose a password first.'); return; }
    $('go').disabled = true;
    post('/api/gate/accept', { token: token, password: $('pw').value }).then(function (a) {
      $('go').disabled = false;
      if (!a[0].ok) { say(a[1].message || 'That did not work. Try again.'); return; }
      $('pw').value = ''; $('f').hidden = true; $('who').hidden = true; $('done').hidden = false; $('lead').textContent = 'Account created';
      if (a[1].secret) { $('key').value = a[1].secret; $('uri').href = a[1].uri; $('keyblock').hidden = false; $('plain').hidden = true; }
    }).catch(function () { $('go').disabled = false; say('Could not reach the server. Try again.'); });
  });
  $('signin').onclick = function () { location.href = '/login.html#account'; };
})();
