'use strict';
// The Radar bot for Discord: one bot, installed by a server admin, that pushes each new message of the channels the admin chooses to Radar (POST /api/ingest).
// What leaves the bot: the cleaned text, the time, a channel LABEL (not its Discord name) and a keyed hash of the author. No Discord id, name or avatar.
// What the bot keeps on disk: per server, the Radar key and the ids and labels of the connected channels (radar-bot-state.json, mode 600). No message is ever written to disk or logged; short queues live in memory.
// This file needs no packages. index.js adds discord.js around it. The bot calls no AI, no database and no email.
const crypto = require('crypto');
const fs = require('fs');

const NOTICE = 'Radar reads this channel to show how the conversation is going. It shows people as P1, P2, P3 and keeps no messages. An admin can stop it with /radar-disconnect.';
const KEY_RE = /^rk_live_[A-Za-z0-9_-]{20,80}$/;

function sanitize(text) {
  if (!text || typeof text !== 'string') return '';
  return text.replace(/<@!?\d+>/g, '[user]').replace(/<#\d+>/g, '[channel]').replace(/<@&\d+>/g, '[role]')
    .replace(/@(everyone|here)/g, '[mention]').replace(/https?:\/\/\S+/g, '[link]').replace(/\w{50,}/g, '[...]').trim().slice(0, 500);
}
function personHash(secret, guildId, userId) {                 // keyed, and per server: the same person in two servers is two people
  return 'p_' + crypto.createHmac('sha256', secret).update(guildId + ':' + userId).digest('hex').slice(0, 24);
}

function createRadarBot(opts) {
  const o = Object.assign({ fetchImpl: globalThis.fetch, flushMs: 2000, maxBatch: 50, maxQueue: 500, retries: 3, backoffMs: 1000, stateFile: './radar-bot-state.json', defaultKey: '' }, opts || {});
  for (const k of ['url', 'secret']) if (!o[k]) throw new Error(`The Radar bot needs ${k}`);
  const url = o.url.replace(/\/+$/, '') + '/api/ingest';
  let state = { guilds: {} };
  try { const s = JSON.parse(fs.readFileSync(o.stateFile, 'utf8')); if (s && s.guilds) state = s; } catch { /* first start */ }
  const save = () => fs.writeFileSync(o.stateFile, JSON.stringify(state), { mode: 0o600 });
  const queues = new Map(); const timers = new Map(); const sending = new Set();

  async function post(key, batch) {
    for (let a = 0; a <= o.retries; a++) {
      try {
        const r = await o.fetchImpl(url, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${key}` }, body: JSON.stringify({ messages: batch }) });
        if (r.ok) return true;
        if (r.status === 401 || r.status === 422) return false;         // a wrong key or a bad message does not get better by trying again
      } catch { /* network: try again */ }
      await new Promise(res => setTimeout(res, o.backoffMs * (a + 1)));
    }
    return false;
  }
  async function flushGuild(gid) {
    const q = queues.get(gid); const g = state.guilds[gid];
    if (!q || !q.length || sending.has(gid)) return;
    sending.add(gid);
    try { while (q.length) { const batch = q.splice(0, o.maxBatch); if (g) await post(g.key, batch); } }    // a batch that cannot be sent is dropped, never stored
    finally { sending.delete(gid); }
  }
  const flush = () => Promise.all([...queues.keys()].map(flushGuild));

  function push(msg) {
    const gid = msg.guildId; const g = gid && state.guilds[gid]; const label = g && g.channels[msg.channelId];
    if (!label || msg.author?.bot || !msg.content) return false;
    const text = sanitize(msg.content); if (!text) return false;
    const q = queues.get(gid) || queues.set(gid, []).get(gid);
    if (q.length >= o.maxQueue) q.shift();                                 // memory is bounded: the oldest waits no longer
    q.push({ channel: label, person: personHash(o.secret, gid, msg.author.id), text, sent_at: new Date(msg.createdTimestamp).toISOString(), reply_to: msg.reference?.messageId ? String(msg.reference.messageId).slice(0, 64) : null });
    if (q.length >= o.maxBatch) flushGuild(gid);
    else if (!timers.has(gid)) { const t = setTimeout(() => { timers.delete(gid); flushGuild(gid); }, o.flushMs); t.unref?.(); timers.set(gid, t); }
    return true;
  }

  const isAdmin = i => !!i.memberPermissions?.has?.('ManageGuild');
  const say = (i, content) => i.reply({ content, ephemeral: true });

  async function handleCommand(i) {
    const name = i.commandName;
    if (name !== 'radar-connect' && name !== 'radar-disconnect' && name !== 'radar-status') return false;
    if (!i.guildId) { await say(i, 'Use this in a server.'); return true; }
    if (!isAdmin(i)) { await say(i, 'Only a server admin can do that.'); return true; }
    const g = state.guilds[i.guildId];
    if (name === 'radar-status') {
      const n = g ? Object.keys(g.channels).length : 0;
      await say(i, n ? `Radar reads ${n} channel${n === 1 ? '' : 's'} here.` : 'Radar reads no channel here. Use /radar-connect with the key from Radar.'); return true;
    }
    const ch = i.options.getChannel('channel') || i.channel;
    if (name === 'radar-connect') {
      const key = (i.options.getString('key') || '').trim() || (!g && KEY_RE.test(o.defaultKey) ? o.defaultKey : '');          // the owner's own key (RADAR_DEFAULT_KEY) saves an admin from pasting it
      if (key && !KEY_RE.test(key)) { await say(i, 'That is not a Radar key. Copy it from Radar: Source, Live, Radar bot.'); return true; }
      if (!key && !g) { await say(i, 'Add the key from Radar first: /radar-connect key:<your key>.'); return true; }
      const guild = state.guilds[i.guildId] || (state.guilds[i.guildId] = { key, channels: {} });
      if (key) guild.key = key;
      const label = (i.options.getString('label') || `Channel ${Object.keys(guild.channels).length + 1}`).replace(/[^A-Za-z0-9_\- ]/g, '').slice(0, 40) || 'Channel';
      guild.channels[ch.id] = label; save();
      try { await ch.send(NOTICE); } catch { /* no right to write: the connection still works */ }
      await say(i, `Radar now reads that channel as "${label}".`);
    } else {
      if (g) { delete g.channels[ch.id]; if (!Object.keys(g.channels).length) delete state.guilds[i.guildId]; save(); }
      await say(i, 'Radar stopped reading that channel.');
    }
    return true;
  }

  function commandDefs(SlashCommandBuilder, ChannelType) {
    const text = ChannelType.GuildText;
    const connect = new SlashCommandBuilder().setName('radar-connect').setDescription('Let Radar read a channel (admins only)')
      .addStringOption(c => c.setName('key').setDescription('The key from Radar (needed the first time)').setRequired(false))
      .addChannelOption(c => c.setName('channel').setDescription('Channel (default: this one)').setRequired(false).addChannelTypes(text))
      .addStringOption(c => c.setName('label').setDescription('Name Radar shows, for example Channel 1').setRequired(false));
    const off = new SlashCommandBuilder().setName('radar-disconnect').setDescription('Stop Radar reading a channel (admins only)')
      .addChannelOption(c => c.setName('channel').setDescription('Channel (default: this one)').setRequired(false).addChannelTypes(text));
    const status = new SlashCommandBuilder().setName('radar-status').setDescription('Show how many channels Radar reads here (admins only)');
    return [connect.toJSON(), off.toJSON(), status.toJSON()];
  }
  function attach(client) { client.on('messageCreate', push); client.on('interactionCreate', i => { if (i.isChatInputCommand?.()) handleCommand(i); }); client.on('guildDelete', g => { delete state.guilds[g.id]; queues.delete(g.id); save(); }); }

  return { push, flush, handleCommand, commandDefs, attach, guilds: () => JSON.parse(JSON.stringify(state.guilds)), queued: () => [...queues.values()].reduce((n, q) => n + q.length, 0) };
}

module.exports = { createRadarBot, sanitize, personHash, NOTICE, KEY_RE };
