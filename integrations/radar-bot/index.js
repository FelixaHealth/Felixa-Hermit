'use strict';
// Starts the Radar bot. Needs: npm install, then a .env (see .env.example). Not tested against the real Discord yet.
const { Client, GatewayIntentBits, SlashCommandBuilder, ChannelType, REST, Routes } = require('discord.js');
const { createRadarBot } = require('./bot');

for (const k of ['DISCORD_TOKEN', 'DISCORD_CLIENT_ID', 'RADAR_URL', 'RADAR_HASH_SECRET']) if (!process.env[k]) { console.error(`Missing ${k}. See .env.example.`); process.exit(1); }
const radar = createRadarBot({ url: process.env.RADAR_URL, secret: process.env.RADAR_HASH_SECRET, stateFile: process.env.RADAR_STATE_FILE || './radar-bot-state.json', defaultKey: process.env.RADAR_DEFAULT_KEY || '' });
const client = new Client({ intents: [GatewayIntentBits.Guilds, GatewayIntentBits.GuildMessages, GatewayIntentBits.MessageContent] });
radar.attach(client);
client.once('clientReady', async () => {
  await new REST({ version: '10' }).setToken(process.env.DISCORD_TOKEN).put(Routes.applicationCommands(process.env.DISCORD_CLIENT_ID), { body: radar.commandDefs(SlashCommandBuilder, ChannelType) });
  console.log('Radar bot is ready.');          // no message and no name is ever logged
});
client.login(process.env.DISCORD_TOKEN);
