# The pull worker (read shared chats on the computer that has Ollama)

The master (this dashboard, with `HERMIT_CONTRIBUTE=1`) keeps shared chats in an inbox. By default (`HERMIT_CONTRIB_WORKER=local`) a thread inside the master reads them through the engine at `HERMIT_ENGINE_URL`.
When the master runs on a public host that cannot reach the computer with Ollama and the Hermit engine, use **pull mode**: the master reads nothing, and `pull_worker.py` on your own computer asks the master for a waiting chat, reads it there with local Ollama, and sends the windows back. The master stores them in the pool `real:app`, exactly as its own thread would. The contract is in `../docs/CONTRIBUTE_API.md`.

## On the master
Set, besides the usual contribution variables:

| Variable | Meaning |
|---|---|
| `HERMIT_CONTRIB_WORKER=pull` | no reader thread starts; chats wait until a pull worker takes them. Default `local`. |
| `HERMIT_WORKER_KEY=<long random text>` | the worker's key, 24 characters or more, not the ingest key. `python3 -c "import secrets;print(secrets.token_urlsafe(48))"`. Unset: the three worker routes answer 404. |
| `HERMIT_CLIENT_IP_HEADER` (optional) | behind a proxy, the header that carries the visitor's address (for example `X-Real-IP`), so the per-address counters of register and of the worker routes count visitors and not the proxy. Set it only when every request really comes through that proxy. |

The key opens three routes and nothing else; the ingest key and the contributor tokens do not open them. A wrong key is counted per address (20 in 10 minutes, then 429), and a worker may make 120 calls a minute.

## On the computer with Ollama
Ollama and the Hermit engine must be running (the engine's address is `HERMIT_ENGINE_URL`, default `http://127.0.0.1:8797`). Then:

```
HERMIT_MASTER_URL=https://your-master.example HERMIT_WORKER_KEY=... python3 owner-dashboard/pull_worker.py
```

- `HERMIT_MASTER_URL` must be `https://...` (plain `http://` is accepted only for `localhost`, because the key goes with every call).
- `HERMIT_PULL_EVERY` is the number of seconds between asks when nothing is waiting (default 60). `--once` works until nothing is waiting and exits (0: all went through, 1: a chat failed or the master could not be reached).
- Or use the helper: copy `pull_worker.env.example` to `pull_worker.env`, fill it in, `chmod 600 pull_worker.env`, then `./owner-dashboard/pull_worker.sh`. The file is git-ignored.
- It takes one chat at a time, reads it with the same code as the master's own worker (`teach_ingest.process`: Ollama, and Claude too for a chat shared under an agreement that names Claude) and posts the windows. A chat for Claude is handed out only while the Claude login switch is on in Master and this computer's engine has both Ollama and a signed-in Claude; until then it waits. No chat is kept on this computer. The folder `~/.hermit-pull-worker` (or `HERMIT_DATA`) holds the lock file and the small key files the project's settings module makes.
- It prints one plain line per chat with counts only (messages, windows, sent, new, already there). No message text is printed or logged. Network trouble is retried with a wait that grows from 5 seconds to 5 minutes. Ctrl-C stops cleanly and gives a chat in progress back. One instance at a time (a lock file).
- If the engine or Ollama is down it does not take a chat at all, so a chat does not use up its tries.

## What the master does with the three routes
All three need the header `X-Hermit-Worker-Key`. Details are in `../docs/CONTRIBUTE_API.md`.
- `GET /api/contribute/inbox/pending?limit=N` (1 to 5): leases chats for 30 minutes and returns the masked text only. A lease that runs out is offered again and counts as a try. Three failed tries mark the chat failed and drop its text.
- `POST /api/contribute/inbox/complete`: stores the windows, records which install they belong to, marks the chat done and drops its text. Repeating the call changes nothing. If the person stopped sharing in the meantime the answer is 410 and nothing is stored.
- `POST /api/contribute/inbox/fail`: a short reason code (never text); counts a try and gives the chat back, to be offered again after 10 minutes.

## Keep it running on a Mac (launchd example, not installed)
Save as `~/Library/LaunchAgents/com.example.hermit-pull-worker.plist`, change the three paths, and keep the settings in `pull_worker.env` (mode 600) rather than in this file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.example.hermit-pull-worker</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>/path/to/felixa-hermit/owner-dashboard/pull_worker.sh</string>
  </array>
  <key>WorkingDirectory</key><string>/path/to/felixa-hermit/owner-dashboard</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>StandardOutPath</key><string>/Users/YOU/Library/Logs/hermit-pull-worker.log</string>
  <key>StandardErrorPath</key><string>/Users/YOU/Library/Logs/hermit-pull-worker.log</string>
</dict>
</plist>
```

Load and stop it (commands to run yourself; nothing here installs it):
```
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.hermit-pull-worker.plist
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/com.example.hermit-pull-worker.plist
```
The log holds counts only. The Mac must be awake and logged in, with Ollama and the engine running; while it sleeps, chats wait in the inbox and are read when it wakes. A chat whose lease ran out while the Mac slept is offered again.

## Check that it works
1. Master: sign in, Teach, Data, **Contributors**. The line "Inbox: N waiting, M being read, K failed" shows the pull mode; the table shows chats and windows per install (install ID only).
2. Share a made-up chat from the app (or any test install). "Waiting" goes to 1; within `HERMIT_PULL_EVERY` seconds the worker prints a line for it, "waiting" goes to 0, and the install's Windows count rises.
3. Teach, Data, Raters: the pool "Chats shared from the Hermit app by contributors" (`real:app`) shows the new windows.
4. Without the worker running, "waiting" stays above zero and nothing is lost: the chats keep waiting in the inbox.
5. `curl -s -H "X-Hermit-Worker-Key: $HERMIT_WORKER_KEY" "$HERMIT_MASTER_URL/api/contribute/inbox/pending?limit=1"` leases a chat if one waits (it then reads as "being read" for 30 minutes unless the worker finishes or the lease runs out), so use the worker for the real check; without the header the answer is 401, and with no key set on the master, 404.
