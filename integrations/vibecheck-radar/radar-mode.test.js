'use strict';
const test = require('node:test'); const assert = require('node:assert'); const fs = require('fs'); const os = require('os'); const path = require('path');
const { createRadarMode, personHash, sanitize } = require('./radar-mode');

function make(extra) {
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rm-')), 'ch.json'); const sent = [];
  const fetchImpl = async (url, init) => { sent.push({ url, init, body: JSON.parse(init.body) }); return { ok: true, status: 200 }; };
  const rm = createRadarMode({ url: 'http://radar.test/', key: 'rk_live_x', secret: 's3cret', channelsFile: file, fetchImpl, flushMs: 5, backoffMs: 1, ...extra });
  return { rm, sent, file };
}
const msg = (o = {}) => ({ channelId: 'c1', content: 'hello there', author: { id: '1234567890', bot: false, username: 'Ann' }, createdTimestamp: Date.now(), ...o });
const reply = () => { const r = { sent: null, reply: async x => { r.sent = x; } }; return r; };

test('pushes only connected channels, skips bots and empty text', async () => {
  const { rm, sent } = make(); rm.channels; 
  const i = { commandName: 'radar-connect', memberPermissions: { has: () => true }, channel: { id: 'c1', send: async () => {} }, options: { getChannel: () => null, getString: () => 'Channel 1' }, ...reply() };
  await rm.handleCommand(i);
  assert.equal(rm.push(msg({ channelId: 'other' })), false);
  assert.equal(rm.push(msg({ author: { id: '9', bot: true } })), false);
  assert.equal(rm.push(msg({ content: '' })), false);
  assert.equal(rm.push(msg()), true); await rm.flush();
  assert.equal(sent.length, 1); assert.equal(sent[0].url, 'http://radar.test/api/ingest'); assert.equal(sent[0].init.headers.Authorization, 'Bearer rk_live_x');
});

test('what leaves the bot has no Discord id, name or channel name', async () => {
  const { rm, sent } = make();
  await rm.handleCommand({ commandName: 'radar-connect', memberPermissions: { has: () => true }, channel: { id: 'c1', name: 'secret-room', send: async () => {} }, options: { getChannel: () => null, getString: () => 'Channel 1' }, ...reply() });
  rm.push(msg({ content: 'hi <@123456789012> see https://x.y/z' })); await rm.flush();
  const raw = JSON.stringify(sent[0].body);
  for (const bad of ['1234567890', 'Ann', 'secret-room', '123456789012', 'https://']) assert.ok(!raw.includes(bad), bad);
  assert.deepEqual(Object.keys(sent[0].body.messages[0]).sort(), ['channel', 'person', 'reply_to', 'sent_at', 'text']);
  assert.equal(sent[0].body.messages[0].person, personHash('s3cret', '1234567890'));
});

test('the hash is keyed: another secret gives another person', () => { assert.notEqual(personHash('a', '1'), personHash('b', '1')); });
test('sanitize cleans mentions, links and long strings', () => { assert.equal(sanitize('@everyone <@1> http://a.b ' + 'x'.repeat(60)), '[mention] [user] [link] [...]'); });

test('only admins connect, a notice is posted, the file holds ids and labels but no message', async () => {
  const { rm, file } = make(); let noticed = null; const r1 = reply();
  await rm.handleCommand({ commandName: 'radar-connect', memberPermissions: { has: () => false }, channel: { id: 'c1' }, options: { getChannel: () => null, getString: () => null }, ...r1 });
  assert.match(r1.sent.content, /admin/); assert.deepEqual(rm.channels(), {});
  const r2 = reply();
  await rm.handleCommand({ commandName: 'radar-connect', memberPermissions: { has: () => true }, channel: { id: 'c1', send: async t => { noticed = t; } }, options: { getChannel: () => null, getString: () => 'Channel 1' }, ...r2 });
  assert.match(noticed, /Person A, B, C/); rm.push(msg({ content: 'private words' })); await rm.flush();
  assert.ok(!fs.readFileSync(file, 'utf8').includes('private words')); assert.deepEqual(JSON.parse(fs.readFileSync(file, 'utf8')), { c1: 'Channel 1' });
  const r3 = reply();
  await rm.handleCommand({ commandName: 'radar-disconnect', memberPermissions: { has: () => true }, channel: { id: 'c1' }, options: { getChannel: () => null }, ...r3 });
  assert.equal(rm.push(msg()), false);
});

test('a failing Radar is retried, then the batch is dropped, never stored', async () => {
  let calls = 0; const { rm } = make({ retries: 2, fetchImpl: async () => { calls++; return { ok: false, status: 503 }; } });
  await rm.handleCommand({ commandName: 'radar-connect', memberPermissions: { has: () => true }, channel: { id: 'c1', send: async () => {} }, options: { getChannel: () => null, getString: () => 'Channel 1' }, ...reply() });
  rm.push(msg()); await rm.flush(); assert.equal(calls, 3); assert.equal(rm.queued(), 0);
});

test('a wrong key is not retried', async () => {
  let calls = 0; const { rm } = make({ fetchImpl: async () => { calls++; return { ok: false, status: 401 }; } });
  await rm.handleCommand({ commandName: 'radar-connect', memberPermissions: { has: () => true }, channel: { id: 'c1', send: async () => {} }, options: { getChannel: () => null, getString: () => 'Channel 1' }, ...reply() });
  rm.push(msg()); await rm.flush(); assert.equal(calls, 1);
});

test('the queue is bounded', async () => {
  const { rm } = make({ maxQueue: 5, maxBatch: 1000, flushMs: 100000, fetchImpl: async () => ({ ok: true, status: 200 }) });
  await rm.handleCommand({ commandName: 'radar-connect', memberPermissions: { has: () => true }, channel: { id: 'c1', send: async () => {} }, options: { getChannel: () => null, getString: () => 'Channel 1' }, ...reply() });
  for (let i = 0; i < 20; i++) rm.push(msg({ content: 'm' + i })); assert.equal(rm.queued(), 5);
});
