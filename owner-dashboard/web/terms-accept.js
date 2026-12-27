/* "Accept and Continue": the three boxes of the agreement, word for word, before the app opens. Addresses are relative, so the page works at every address the app has. */
(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  if (/^\/vip\//.test(location.pathname)) document.documentElement.classList.add('vip');
  var next = new URLSearchParams(location.search).get('next') || '';
  var onward = /^[a-z-]+\.html$/.test(next) ? next : './';
  var info = null;

  function say(t) { $('msg').textContent = t; }
  function ticks() { return Array.prototype.slice.call(document.querySelectorAll('#boxes input')); }
  function ready() { $('go').disabled = !(ticks().every(function (c) { return c.checked; }) && ($('email').hidden || /\S@\S+\.\S/.test($('email').value))); }

  function show(s) {
    info = s;
    $('intro').textContent = s.intro;
    s.boxes.forEach(function (b) {
      var row = document.createElement('label'), c = document.createElement('input'), t = document.createElement('span'), a = document.createElement('a');
      row.className = 'box'; c.type = 'checkbox'; c.name = b.key; c.addEventListener('change', ready);
      t.textContent = b.text; a.href = b.url; a.target = '_blank'; a.rel = 'noopener'; a.textContent = 'Read';
      t.appendChild(a); row.appendChild(c); row.appendChild(t); $('boxes').appendChild(row);
    });
    $('boxes').style.display = 'grid'; $('boxes').style.gap = '10px';
    s.notes.forEach(function (n) { var p = document.createElement('p'); p.textContent = n; $('notes').appendChild(p); });
    $('email').hidden = !!s.email; $('email').addEventListener('input', ready);
    $('f').hidden = false; $('out').hidden = false;
  }

  $('f').addEventListener('submit', function (e) {
    e.preventDefault();
    var boxes = {}; ticks().forEach(function (c) { boxes[c.name] = c.checked; });
    $('go').disabled = true; say('');
    fetch('api/terms', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ boxes: boxes, email: $('email').value.trim() }) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { if (!r.ok) throw new Error(j.message || j.error || 'Something went wrong. Try again.'); }); })
      .then(function () { location.replace(onward); })
      .catch(function (err) { say(err.message); ready(); });
  });

  $('out').addEventListener('click', function () {
    fetch(info.logout, { method: 'POST', credentials: 'same-origin' }).then(function () { location.replace('login.html'); }, function () { location.replace('login.html'); });
  });

  fetch('api/terms', { credentials: 'same-origin', cache: 'no-store' }).then(function (r) {
    if (r.status === 401) return location.replace('login.html');
    return r.json().then(function (s) { if (!s.needed) return location.replace(onward); show(s); });
  }).catch(function () { say('No connection. Try again.'); });
})();
