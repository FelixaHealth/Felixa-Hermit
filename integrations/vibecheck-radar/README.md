# Radar mode for the Vibecheck bot

`radar-mode.js` makes the bot push each new message of the channels an admin connects to Radar (`POST /api/ingest`). Design: `docs/SOURCE_LIVE_DISCORD.md`. Tests: `node --test` in this folder (8 tests, no packages needed).

## Put it in the bot (4 small edits to `index.js`)
1. Copy `radar-mode.js` next to the bot's `index.js`.
2. After the clients are made:
```js
const { createRadarMode } = require('./radar-mode');
const radar = process.env.RADAR_URL ? createRadarMode({ url: process.env.RADAR_URL, key: process.env.RADAR_SOURCE_KEY, secret: process.env.RADAR_HASH_SECRET }) : null;
if (radar) radar.attach(client);
```
3. In `registerCommands()` add `...(radar ? radar.commandDefs(SlashCommandBuilder, ChannelType) : [])` to the `body` list.
4. The bot already has the Message Content intent and `GuildMessages`. Nothing else changes: `/vibe` is untouched, and Radar mode never calls OpenAI, Supabase or email.

## Settings (`.env`)
- `RADAR_URL`: where Radar runs, for example `https://radar.example`.
- `RADAR_SOURCE_KEY`: the key from Radar's Source page (shown once).
- `RADAR_HASH_SECRET`: a long random text kept only in the bot. Radar never sees it. Changing it makes every person a new Person A, B, C.

## What an admin does in Discord
`/radar-connect` in a channel (optional label such as `Channel 1`). The bot posts a notice there that Radar reads it. `/radar-disconnect` stops it. Both need the Manage Server right.

## What leaves the bot
The cleaned text (mentions, links and long strings removed), the time, the label, a keyed hash of the author, the id of the message it answers. No Discord id, name, avatar or channel name. Kept on disk: only channel ids and labels in `radar-channels.json`.

## Not done
- `/vibe` itself still emails flagged message texts and sends text to OpenAI. For a Radar-only deployment, do not register `/vibe`.
