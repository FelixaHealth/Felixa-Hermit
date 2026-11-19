'use strict';
const test = require('node:test'); const assert = require('node:assert'); const fs = require('fs'); const os = require('os'); const path = require('path');
const { createRadarBot, personHash, sanitize } = require('./bot');
const KEY1 = 'rk_live_' + 'A'.repeat(32), KEY2 = 'rk_live_' + 'B'.repeat(32);

function make(extra) {
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rb-')), 'state.json'); const sent = [];
  const fetchImpl = async (url, init) => { sent.push({ url, init, body: JSON.parse(init.body) }); return { ok: true, status: 200 }; };
  const bot = createRadarBot({ url: 'http://radar.test/', secret: 's3cret', stateFile: file, fetchImpl, flushMs: 5, backoffMs: 1, ...extra });
  return { bot, sent, file };
}
const cmd = (name, o = {}) => ({ commandName: name, guildId: o.guildId ?? 'g1', memberPermissions: { has: () => o.admin ?? true }, channel: { id: o.chan ?? 'c1', name: 'secret-room', send: o.send ?? (async () => {}) },
  options: { getChannel: () => null, getString: n => ({ key: o.key ?? null, label: o.label ?? 'Channel 1' })[n] },
  sent: null, async reply(x) { this.sent = x; } });
const msg = (o = {}) => ({ guildId: 'g1', channelId: 'c1', content: 'hello there', author: { id: '1234567890', bot: false, username: 'Ann' }, createdTimestamp: Date.now(), ...o });

test('an admin connects with the key; only that channel is read; bots and empty text are skipped', async () => {
  const { bot, sent } = make(); const i = cmd('radar-connect', { key: KEY1 });
  assert.equal(await bot.handleCommand(i), true); assert.match(i.sent.content, /Channel 1/);
  assert.equal(bot.push(msg({ channelId: 'other' })), false); assert.equal(bot.push(msg({ author: { id: '9', bot: true } })), false); assert.equal(bot.push(msg({ content: '' })), false);
  assert.equal(bot.push(msg({ guildId: 'g-unknown' })), false);
  assert.equal(bot.push(msg()), true); await new Promise(r => setTimeout(r, 30)); await bot.flush();
  assert.equal(sent.length, 1); assert.equal(sent[0].url, 'http://radar.test/api/ingest'); assert.equal(sent[0].init.headers.Authorization, `Bearer ${KEY1}`);
});

test('two servers use their own keys and their own people', async () => {
  const { bot, sent } = make();
  await bot.handleCommand(cmd('radar-connect', { key: KEY1, guildId: 'g1' })); await bot.handleCommand(cmd('radar-connect', { key: KEY2, guildId: 'g2' }));
  bot.push(msg({ guildId: 'g1' })); bot.push(msg({ guildId: 'g2' })); await new Promise(r => setTimeout(r, 30)); await bot.flush();
  const byKey = Object.fromEntries(sent.map(s => [s.init.headers.Authorization, s.body.messages[0].person]));
  assert.deepEqual(Object.keys(byKey).sort(), [`Bearer ${KEY1}`, `Bearer ${KEY2}`]); assert.notEqual(byKey[`Bearer ${KEY1}`], byKey[`Bearer ${KEY2}`]);
  assert.equal(byKey[`Bearer ${KEY1}`], personHash('s3cret', 'g1', '1234567890'));
});

test('what leaves the bot has no Discord id, name or channel name', async () => {
  const { bot, sent } = make(); await bot.handleCommand(cmd('radar-connect', { key: KEY1 }));
  bot.push(msg({ content: 'hi <@123456789012> see https://x.y/z' })); await new Promise(r => setTimeout(r, 30)); await bot.flush();
  const raw = JSON.stringify(sent[0].body); for (const bad of ['1234567890', 'Ann', 'secret-room', '123456789012', 'https://']) assert.ok(!raw.includes(bad), bad);
  assert.deepEqual(Object.keys(sent[0].body.messages[0]).sort(), ['channel', 'person', 'reply_to', 'sent_at', 'text']);
});

test('only admins; a wrong key is refused and not stored; the key is never echoed back', async () => {
  const { bot } = make();
  const a = cmd('radar-connect', { key: KEY1, admin: false }); await bot.handleCommand(a); assert.match(a.sent.content, /admin/); assert.deepEqual(bot.guilds(), {});
  const b = cmd('radar-connect', { key: 'not-a-key' }); await bot.handleCommand(b); assert.match(b.sent.content, /not a Radar key/); assert.deepEqual(bot.guilds(), {});
  const c = cmd('radar-connect', {}); await bot.handleCommand(c); assert.match(c.sent.content, /Add the key/);
  const d = cmd('radar-connect', { key: KEY1 }); await bot.handleCommand(d); assert.ok(!d.sent.content.includes(KEY1));
});

test('the notice is posted; the file holds the key, ids and labels but no message, and is private', async () => {
  const { bot, file } = make(); let noticed = null;
  await bot.handleCommand(cmd('radar-connect', { key: KEY1, send: async t => { noticed = t; } })); assert.match(noticed, /P1, P2, P3/);
  bot.push(msg({ content: 'private words' })); await bot.flush();
  const raw = fs.readFileSync(file, 'utf8'); assert.ok(!raw.includes('private words')); assert.deepEqual(JSON.parse(raw), { guilds: { g1: { key: KEY1, channels: { c1: 'Channel 1' } } } });
  assert.equal(fs.statSync(file).mode & 0o777, 0o600);
});

test('disconnect stops reading; the last channel removes the key too', async () => {
  const { bot } = make(); await bot.handleCommand(cmd('radar-connect', { key: KEY1 }));
  const r = cmd('radar-disconnect'); await bot.handleCommand(r); assert.equal(bot.push(msg()), false); assert.deepEqual(bot.guilds(), {});
});

test('a failing Radar is retried, then the batch is dropped, never stored', async () => {
  let calls = 0; const { bot } = make({ retries: 2, fetchImpl: async () => { calls++; return { ok: false, status: 503 }; } });
  await bot.handleCommand(cmd('radar-connect', { key: KEY1 })); bot.push(msg()); await new Promise(r => setTimeout(r, 30)); await bot.flush();
  await new Promise(r => setTimeout(r, 60)); assert.equal(calls, 3); assert.equal(bot.queued(), 0);
});

test('a wrong key at Radar is not retried', async () => {
  let calls = 0; const { bot } = make({ fetchImpl: async () => { calls++; return { ok: false, status: 401 }; } });
  await bot.handleCommand(cmd('radar-connect', { key: KEY1 })); bot.push(msg()); await new Promise(r => setTimeout(r, 40)); await bot.flush(); assert.equal(calls, 1);
});

test('the state survives a restart; the queue is bounded', async () => {
  const a = make(); await a.bot.handleCommand(cmd('radar-connect', { key: KEY1 }));
  const b = createRadarBot({ url: 'http://radar.test', secret: 's3cret', stateFile: a.file, fetchImpl: async () => ({ ok: false, status: 401 }), maxQueue: 3, flushMs: 100000 });
  for (let i = 0; i < 10; i++) assert.equal(b.push(msg()), true); assert.equal(b.queued(), 3);
});

test('status and sanitize', async () => {
  const { bot } = make(); const s = cmd('radar-status'); await bot.handleCommand(s); assert.match(s.sent.content, /no channel/);
  assert.equal(sanitize('@everyone <@1> http://a.b ' + 'x'.repeat(60)), '[mention] [user] [link] [...]');
  assert.equal(await bot.handleCommand({ commandName: 'vibe' }), false);
});

test('a default key from the owner connects a server without pasting it, and a bad default is ignored', async () => {
  const a = make({ defaultKey: KEY1 }); const i = cmd('radar-connect', {}); await a.bot.handleCommand(i);
  assert.match(i.sent.content, /Channel 1/); assert.equal(a.bot.guilds().g1.key, KEY1);
  const b = make({ defaultKey: 'not-a-key' }); const j = cmd('radar-connect', {}); await b.bot.handleCommand(j); assert.match(j.sent.content, /Add the key/);
});
