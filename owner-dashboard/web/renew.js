'use strict';
// The page behind the button of a reminder e-mail: it sends the request by itself, so one tap in the mail is all it takes.
// It sends only once the page is on screen, and by script, so a mail scanner that fetches the link asks for nothing.
(() => {
  const $ = id => document.getElementById(id), q = new URLSearchParams(location.search), t = q.get('t') || '';
  let no = q.get('no') === '1';   // the "No thanks" link of the same mail
  function look(app) {
    const name = app === 'phantom' ? 'Felixa Phantom' : 'Felixa Hermit';
    document.body.className = app === 'phantom' ? 'phantom' : 'hermit';
    $('logo').src = app === 'phantom' ? 'phantom-logo.png' : 'hermit-logo.png'; $('logo').alt = name; $('logo').hidden = false; document.title = name;
    return name;
  }
  const show = (head, line) => { $('head').textContent = head; $('line').textContent = line; };
  const link = (href, text) => { const a = $('open'); a.href = href; a.textContent = text; a.hidden = false; };
  async function send() {
    $('again').hidden = true; $('open').hidden = true; show(no ? 'One moment…' : 'Sending your request…', '');
    try {
      const r = await fetch('api/license/renew', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(no ? { t, no: true } : { t }) });
      const d = await r.json().catch(() => ({}));
      if (r.status === 404) { show('This link has expired', 'Ask again on our website.'); link('https://www.felixahealth.com/', 'Open the website'); return; }
      if (!r.ok) { show('Not sent', d.error || 'Try again in a moment.'); $('again').hidden = false; return; }
      const name = look(d.app);
      if (d.declined) { show('Noted', d.org_name + ' · no more reminders.'); $('again').textContent = 'Request access after all'; $('again').hidden = false; return; }
      if (d.current) show('Your access is active', d.org_name + ' · until ' + new Date(d.until * 1000).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }));
      else show(d.already ? 'Already sent' : 'Request sent', d.org_name + ' · we answer by e-mail.');
      link(d.open, 'Open ' + name);
    } catch (e) { show('Not sent', 'Check your connection.'); $('again').hidden = false; }
  }
  look(q.get('a'));
  $('again').addEventListener('click', () => { if ($('head').textContent === 'Noted') { no = false; $('again').textContent = 'Try again'; } send(); });
  if (document.visibilityState === 'visible') send();
  else document.addEventListener('visibilitychange', function seen() { if (document.visibilityState === 'visible') { document.removeEventListener('visibilitychange', seen); send(); } });
})();
