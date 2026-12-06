# Deploy on Railway

One Railway service runs Hermit Master (with the training lab screens: Teach and Models), the engine, and the Hermit app behind its gateway. Nothing else is needed for the first deploy. The root `Dockerfile` builds it; Railway finds it by itself.

## The order
1. **Hermit Master with the training lab and the Hermit app.** One service, this repository. Steps A to H below. The Teach page (labelling) and the Models page live in Master. The training itself runs on your Mac (it needs Apple silicon) and reports to Master over the internet.
2. **The app address.** A second domain on the same service (step E). Customers use this one.
3. **Felixa Community Check.** A separate service in the same Railway project, from its own repository, with its own domain (for example `check.felixahealth.com`). Do it after 1 and 2 work. Send me the repository name and its type (Node, Python, Dockerfile) and I write its steps.

## A. Create the service
Railway, New Project, Deploy from GitHub repo, choose `FelixaHealth/Felixa-Hermit` (allow Railway to see this private repo). Open the service, Settings, Source, and set the branch to `hermit-master` (use `main` after the pull request is merged). Every push to that branch redeploys.

## B. Add a volume
Service, add a Volume, mount path `/data`. This holds the database. Do not skip it: without it every deploy starts empty.

## C. Variables
Service, Variables. Make the long random values with `openssl rand -hex 32` on your Mac (one command, one value each).

| Variable | Value |
|---|---|
| `HERMIT_SECRET` | long random |
| `HERMIT_INGEST_KEY` | long random. The Mac needs this one later. |
| `HERMIT_VAULT_KEY` | long random. Keep a copy somewhere else: it unlocks the stored keys. |
| `HERMIT_OWNER_EMAIL` | your e-mail |
| `HERMIT_OWNER_PASSWORD` | 12 or more characters. Delete this variable after the first sign-in. |
| `HERMIT_APP_HOST` | `app.felixahealth.com` |
| `HERMIT_APP_URL` | `https://app.felixahealth.com` |

Railway sets `PORT` itself. Optional later: the e-mail variables (`HERMIT_SMTP_HOST`, `HERMIT_SMTP_PORT`, `HERMIT_SMTP_USER`, `HERMIT_SMTP_PASSWORD`, `HERMIT_MAIL_FROM` for Hermit's mails to customers, `HERMIT_MASTER_MAIL_FROM` for Hermit Master's own mails, `HERMIT_PUBLIC_URL`; port 465 uses SSL by itself; with `HERMIT_SMTP_HOST=smtp.resend.com` mail goes through Resend's HTTPS API instead, with the password as the API key, because Railway blocks SMTP ports below the Pro plan; Teach, Outbox, "Send me a test e-mail" checks both senders) and `HERMIT_BRAVE_KEY`.

## D. Deploy
Railway builds and starts it. The service is healthy when `/healthz` answers (Railway checks it).

## E. Test first on Railway's own free address (no DNS yet)
Service, Settings, Networking, Generate Domain. Railway gives an address like `something.up.railway.app`. Leave `HERMIT_APP_HOST` and `HERMIT_APP_URL` out of the variables for this test. Open the address: Hermit Master answers. Do steps F and G on it. The customers' app needs its own second name, so it comes in the next step.

## E2. Your own names (master. and app.)
You do not need to buy a domain. Keep `felixahealth.com` where it is (Squarespace, your website) and add two subdomains: master (the owner place that approves access and payments) and app (the Hermit app) to it. Nothing about your website changes.
1. Railway: service, Settings, Networking, Custom Domain, add `master.felixahealth.com`. Railway shows a **CNAME** value and a **TXT** value. It needs both.
2. Find where your DNS is kept. The domain was bought at GoDaddy, but its records live wherever its nameservers point. On your Mac run `nslookup -type=NS felixahealth.com`. Names ending in `domaincontrol.com` mean GoDaddy; names that mention Squarespace mean Squarespace.
   - **GoDaddy:** My Products, the domain, DNS, Add New Record. CNAME: Name `master`, Value as Railway shows. TXT: Name and Value exactly as Railway shows, leaving off the `.felixahealth.com` part (GoDaddy adds it).
   - **Squarespace:** Domains, `felixahealth.com`, DNS settings, Add record. Same two records.
   - Never change or delete the existing `@` and `www` records: they keep your Squarespace website working. If a record named `master` or `app` already exists, stop and check it first.
3. Wait. Railway's status changes to a green check and HTTPS appears by itself. DNS can take minutes to a few hours.
4. Repeat 1 to 3 for `app.felixahealth.com`.
5. Add the variables `HERMIT_APP_HOST=app.felixahealth.com` and `HERMIT_APP_URL=https://app.felixahealth.com`. Railway redeploys.
6. Do not remove and re-add a domain without need: Railway can change the value it asks for, and the record must match the newest one.
The Hobby plan allows 2 custom domains per service, which is exactly these two. Master moved from hermit. to master.: remove the old hermit. domain in Railway first (it frees the slot), then add master.

## E3. Master at www.felixahealth.com/master

The website service passes everything under `/master` to Hermit Master, so the owner opens Master at `https://www.felixahealth.com/master`. Master's API stays at `https://master.felixahealth.com`: installed Hermit apps (licence, sharing) and the Mac pipeline keep using that address unchanged.

1. Make one long random secret (for example `openssl rand -hex 32`).
2. Hermit Master service, Variables: `HERMIT_PROXY_SECRET` = the secret, `HERMIT_PUBLIC_URL` = `https://www.felixahealth.com/master`, `HERMIT_PASSKEY_DOMAIN` = `felixahealth.com`.
3. Website service (Felixa-Hermit), Variables: `HERMIT_PROXY_SECRET` = the same secret, `HERMIT_MASTER_UPSTREAM` = `https://master.felixahealth.com`. Keep `HERMIT_MASTER_ADDRESS` as it is.
4. Open `https://www.felixahealth.com/master`, sign in, add Face ID again under Settings if your passkey was made before `HERMIT_PASSKEY_DOMAIN` was set.
5. Only then, Hermit Master service: `HERMIT_CANONICAL_URL` = `https://www.felixahealth.com/master`. Page visits to master.felixahealth.com now go to the new address (308); `/api/...` is never redirected.

Undo: remove `HERMIT_CANONICAL_URL` and master.felixahealth.com works as before.


## F. First sign-in
Open `https://master.felixahealth.com`. In Railway open Deployments, View logs, and find the line "Owner ... created". It holds `secret=` followed by letters. In your authenticator app choose "enter a setup key", use your e-mail as the name and those letters as the key. Sign in with your e-mail, password and the six-digit code. Then delete `HERMIT_OWNER_PASSWORD` from the variables.

## G. First customer
Master, New organization (Trial). Open it, App access shows the address and the code. Fill `deploy/customer/MESSAGE_TO_CUSTOMER.md`, attach `Hermit_Customer_Guide.pdf`, send.

## H. Connect the training lab on your Mac
In the Mac pipeline config set `publish.url` to `https://master.felixahealth.com` and keep the value of `HERMIT_INGEST_KEY` in the Mac's environment variable `HERMIT_KEY`. Each training run then appears on the Models tab.

## Know before customers use it
- **The reader.** There is no Ollama on Railway, so reads use the word rules, which are far weaker on escalation points (`docs/STATUS_TEACH_AND_ACCURACY_2026-11-30.md`). This is fine to look around and test. For customers, reach Ollama on your Mac first (a Tailscale link from the service, a step I can build) or tell customers it is a preview. With `HERMIT_READER=ollama` reads are refused instead of falling back.
- **One copy only.** Do not scale the service to more than one replica: the database is a single file and the gateway keeps some state in memory.
- **Backups.** Nothing backs up the volume yet. Check the volume's backup option in Railway (not verified for your plan) and keep a copy of the vault key.
- **Visitor addresses.** `HERMIT_TRUST_PROXY=1` makes Master read each visitor's address from Railway's proxy. After the first deploy, sign in wrongly twice from your phone and then from your laptop: if the second device is also locked, tell me.
- **Cost.** The Hobby plan is $5 a month and includes $5 of usage. One small always-on service often fits inside it (my estimate; watch Usage in the first week).
- **Not tested here:** the Railway build itself and the platform's domains. The container's start script, the engine, the dashboard, the gateway and the first-owner step were run together on a copy laid out like the image.

## Updating
Push to the branch. Railway rebuilds and swaps in the new version.

## Link Ollama on your Mac to Railway (Tailscale)
Railway has no Ollama. Tailscale gives it a private road to the Ollama on your Mac, so the Hermit engine is on and the models you train on the Mac are the ones that read.

1. **Mac:** install Tailscale (tailscale.com/download), sign in, keep it running. Then in Terminal: `tailscale serve --bg --tcp 11434 tcp://localhost:11434` (it shares Ollama on the private network only, not on your home Wi-Fi). Note the Mac's Tailscale address: `tailscale ip -4`.
2. **Tailscale admin page > Settings > Keys:** make an auth key (Reusable on, Ephemeral on, 90 days). 
3. **Railway > service > Variables:** add `TS_AUTHKEY` (the key) and `TS_OLLAMA_HOST` (the Mac's address, like 100.x.y.z). Redeploy.
4. Hermit Master shows the Hermit engine tile green when the Mac is awake, Tailscale is on and Ollama is open. Keep the Mac awake (System Settings > Battery > Options > Prevent automatic sleeping on power adapter). When the key expires (90 days) make a new one.

How it works: `railway/start.sh` starts `tailscaled` without a network device and `railway/ts_forward.py`, which makes 127.0.0.1:11434 inside the container lead to the Mac. The engine and Hermit Master need no other setting.
