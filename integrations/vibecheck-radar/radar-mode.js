'use strict';
// Radar mode for the Vibecheck bot: pushes each new message of the chosen channels to Radar (POST /api/ingest). See docs/SOURCE_LIVE_DISCORD.md.
// What leaves the bot: the cleaned text, the time, a channel LABEL (not its Discord name) and a keyed hash of the author. No Discord id, name or avatar.
// What the bot keeps: the ids of the connected channels and their labels (radar-channels.json). No message is ever written to disk or logged; a short queue lives in memory.
// This module calls no AI, no Supabase and no email. In Radar mode a message goes to Radar and nowhere else.
const crypto = require('crypto');
const fs = require('fs');

const NOTICE = 'Radar reads this channel to show how the conversation is going. It shows people as Person A, B, C and keeps no messages. An admin can stop it with /radar-disconnect.';

function sanitize(text) {                                    // the same cleaning as the bot's own sanitize()
  if (!text || typeof text !== 'string') return '';
  return text.replace(/<@!?\d+>/g, '[user]').replace(/<#\d+>/g, '[channel]').replace(/<@&\d+>/g, '[role]')
    .replace(/@(everyone|here)/g, '[mention]').replace(/https?:\/\/\S+/g, '[link]').replace(/\w{50,}/g, '[...]').trim().slice(0, 500);
}

function personHash(secret, userId) {                        // keyed, so a Discord id cannot be found by hashing guesses without the secret
  return 'p_' + crypto.createHmac('sha256', secret).update(String(userId)).digest('hex').slice(0, 24);
}

function createRadarMode(opts) {
  const o = Object.assign({ fetchImpl: globalThis.fetch, flushMs: 2000, maxBatch: 50, maxQueue: 500, retries: 3, backoffMs: 1000, channelsFile: './radar-channels.json' }, opts || {});
  for (const k of ['url', 'key', 'secret']) if (!o[k]) throw new Error(`Radar mode needs ${k}`);
  const url = o.url.replace(/\/+$/, '') + '/api/ingest';
  let channels = {}; let queue = []; let timer = null; let sending = false;
  try { channels = JSON.parse(fs.readFileSync(o.channelsFile, 'utf8')); } catch { channels = {}; }
  const saveChannels = () => fs.writeFileSync(o.channelsFile, JSON.stringify(channels), { mode: 0o600 });

  async function post(batch) {
    for (let a = 0; a <= o.retries; a++) {
      try {
        const r = await o.fetchImpl(url, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${o.key}` }, body: JSON.stringify({ messages: batch }) });
        if (r.ok) return true;
        if (r.status === 401 || r.status === 422) return false;            // a wrong key or a bad message does not get better by trying again
      } catch { /* network: try again */ }
      await new Promise(res => setTimeout(res, o.backoffMs * (a + 1)));
    }
    return false;
  }

  async function flush() {
    if (sending || !queue.length) return;
    sending = true;
    try { while (queue.length) { const batch = queue.splice(0, o.maxBatch); await post(batch); } }       // a batch that cannot be sent is dropped, never stored
    finally { sending = false; }
  }

  function push(msg) {
    const label = channels[msg.channelId];
    if (!label || msg.author?.bot || !msg.content) return false;
    const text = sanitize(msg.content);
    if (!text) return false;
    if (queue.length >= o.maxQueue) queue.shift();                          // memory is bounded: the oldest waits no longer
    queue.push({ channel: label, person: personHash(o.secret, msg.author.id), text, sent_at: new Date(msg.createdTimestamp).toISOString(), reply_to: msg.reference?.messageId ? String(msg.reference.messageId).slice(0, 64) : null });
    if (queue.length >= o.maxBatch) flush(); else if (!timer) { timer = setTimeout(() => { timer = null; flush(); }, o.flushMs); timer.unref?.(); }
    return true;
  }

  const isAdmin = i => !!i.memberPermissions?.has?.('ManageGuild');

  async function handleCommand(i) {
    if (i.commandName !== 'radar-connect' && i.commandName !== 'radar-disconnect') return false;
    if (!isAdmin(i)) { await i.reply({ content: 'Only a server admin can do that.', ephemeral: true }); return true; }
    const ch = i.options.getChannel('channel') || i.channel;
    if (i.commandName === 'radar-connect') {
      const label = (i.options.getString('label') || `Channel ${Object.keys(channels).length + 1}`).replace(/[^A-Za-z0-9_\- ]/g, '').slice(0, 40) || 'Channel';
      channels[ch.id] = label; saveChannels();
      try { await ch.send(NOTICE); } catch { /* no right to write: the connection still works */ }
      await i.reply({ content: `Radar now reads that channel as "${label}".`, ephemeral: true });
    } else {
      delete channels[ch.id]; saveChannels();
      await i.reply({ content: 'Radar stopped reading that channel.', ephemeral: true });
    }
    return true;
  }

  function commandDefs(SlashCommandBuilder, ChannelType) {
    const connect = new SlashCommandBuilder().setName('radar-connect').setDescription('Let Radar read a channel (admins only)')
      .addChannelOption(c => c.setName('channel').setDescription('Channel (default: this one)').setRequired(false).addChannelTypes(ChannelType.GuildText))
      .addStringOption(c => c.setName('label').setDescription('Name Radar shows, for example Channel 1').setRequired(false));
    const off = new SlashCommandBuilder().setName('radar-disconnect').setDescription('Stop Radar reading a channel (admins only)')
      .addChannelOption(c => c.setName('channel').setDescription('Channel (default: this one)').setRequired(false).addChannelTypes(ChannelType.GuildText));
    return [connect.toJSON(), off.toJSON()];
  }

  function attach(client) { client.on('messageCreate', push); client.on('interactionCreate', i => { if (i.isChatInputCommand?.()) handleCommand(i); }); }

  return { push, flush, handleCommand, commandDefs, attach, channels: () => ({ ...channels }), queued: () => queue.length };
}

module.exports = { createRadarMode, sanitize, personHash, NOTICE };
