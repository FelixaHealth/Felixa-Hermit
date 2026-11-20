# Live Twitch source

Felixa Hermit reads the public chat of one Twitch channel while it is live. No key, no login, no bot to install.

- **Start:** `POST /api/sources/twitch` with `{"channel": "name"}`. The answer is the live source (kind `twl`), the same shape as `GET /api/sources`.
- **Stop:** `DELETE /api/sources/{id}` (ends the reader and drops the window).
- **How:** `server/ptb_app/live_twitch.py` opens a TLS connection to `irc.chat.twitch.tv:6697` as a guest (`justinfan<number>`), asks for message tags, joins the channel and reads. It never sends to the chat. It reconnects by itself.
- **What is kept:** the same rules as every live source (`ingest.py`). Text only in memory, in a window of the last messages. A restart empties it and ends the reader. The source is not written to `live_sources.json`.
- **People:** the Twitch user id becomes a keyed hash (key made at start-up, never saved), then P1, P2, P3. No name or id is stored.
- **Limits:** public channels only. At most 5 channels at once. Twitch may change or close the feed without notice.
- **Tests:** `tests/test_live_twitch.py` (a made-up IRC server on this computer). Checked once by hand against live public channels: it connected and filled the window (87 messages from 80 people in 15 seconds on one busy channel).
- **In the real app:** the **Sources** page (side menu, `web/js/sources_page.js`) has three tabs: Live (a public Twitch channel), Upload (a chat or voice file) and Scrape (a link). Every source has Read now (word rules, no AI), Open results (makes it the chat of the page; it asks before replacing results) and Stop or Remove. **Not done yet:** pasting text, the scraper keys, marking who spoke in a voice file, and AI reading of a live source.
