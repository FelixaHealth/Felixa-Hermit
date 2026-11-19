# Radar bot for Discord

One bot that a server admin adds to their server. The admin types `/radar-connect` with the key from Radar's Source page (Live, Radar bot) in the channels Radar may read. Each new message goes to Radar (`POST /api/ingest`); Radar shows people as P1, P2, P3 and keeps nothing.

## Files
- `bot.js`: all the logic, no packages needed. Tested: `node --test` in this folder (10 tests with stand-in Discord objects).
- `index.js`: starts the bot with discord.js (`npm install`, then `npm start`). Not tested against the real Discord yet.

## Set up (once, by you)
1. In the Discord developer portal make an application, add a bot, turn on the **Message Content** intent, copy the token and the application id.
2. Copy `.env.example` to `.env` and fill it in. `RADAR_HASH_SECRET` is a long random text kept only in the bot.
3. Invite link for the Discord application "Felixa Radar" (application id 1573086316659478528, made in the developer portal, Message Content intent on, Public Bot on): `https://discord.com/oauth2/authorize?client_id=1573086316659478528&scope=bot%20applications.commands&permissions=3072` (view channels, send messages for the notice). `DISCORD_CLIENT_ID` in `.env` is the same id.
4. `npm install && npm start`. The bot must stay online and be able to reach Radar's address (`RADAR_URL`).

## In Discord (each admin)
- `/radar-connect key:<key>` in a channel (optional `label`, for example Channel 1). The bot posts a notice that Radar reads the channel. The reply is only visible to the admin and never repeats the key.
- `/radar-disconnect` stops a channel. `/radar-status` shows how many channels are read. All three need the Manage Server right.

## What leaves the bot
The cleaned text (mentions, links and long strings removed), the time, the label, a keyed hash of the author (different in every server), the id of the message it answers. No Discord id, name, avatar or channel name.

## What the bot keeps
On disk, in `radar-bot-state.json` (mode 600): per server the Radar key and the ids and labels of the connected channels. No message is ever written to disk or logged; short queues in memory are bounded, and a batch Radar cannot take is dropped.

## Not done
- Not run against the real Discord. Message Content access needs Discord's approval once the bot is in 100 or more servers.
- Radar must be reachable from where the bot runs; it is not hosted yet.
- Not wired to the Vibecheck bot: this is a separate bot with no `/vibe`, so no email and no OpenAI.

## Keys and the owner dashboard
- `RADAR_DEFAULT_KEY` in `.env` (optional): `/radar-connect` without a key uses it, so an admin does not paste anything. The bot remembers each server's key in `radar-bot-state.json`.
- Radar can be linked to Felixa Hermit (set `HERMIT_URL`, `HERMIT_INGEST_KEY`, `RADAR_ORG_ID`, optional `RADAR_WORKPLACE` on the Radar server). Every new Radar key is then remembered in Hermit's **Keys** card and is refused until the owner allows it for an organization or a workplace.
