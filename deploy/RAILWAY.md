# Deploy on Railway

One Railway service runs Felixa Master (with the training lab screens: Teach and Trained models), the engine, and the Hermit app behind its gateway. Nothing else is needed for the first deploy. The root `Dockerfile` builds it; Railway finds it by itself.

## The order
1. **Felixa Master with the training lab and the Hermit app.** One service, this repository. Steps A to H below. The Teach page (labelling) and the Trained models page live in Master. The training itself runs on your Mac (it needs Apple silicon) and reports to Master over the internet.
2. **The app address.** A second domain on the same service (step E). Customers use this one.
3. **Felixa Community Check.** A separate service in the same Railway project, from its own repository, with its own domain (for example `check.felixahealth.com`). Do it after 1 and 2 work. Send me the repository name and its type (Node, Python, Dockerfile) and I write its steps.

## A. Create the service
Railway, New Project, Deploy from GitHub repo, choose `FelixaHealth/Felixa-Hermit` (allow Railway to see this private repo). Open the service, Settings, Source, and set the branch to `hermit-master`. It is the default branch of the repository and holds all current work (`main` is old history). Every push to that branch redeploys.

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

Railway sets `PORT` itself. Optional later: the e-mail variables (`HERMIT_SMTP_HOST`, `HERMIT_SMTP_PORT`, `HERMIT_SMTP_USER`, `HERMIT_SMTP_PASSWORD`, `HERMIT_MAIL_FROM` for Hermit's mails to customers, `HERMIT_MASTER_MAIL_FROM` for Felixa Master's own mails, `HERMIT_PUBLIC_URL`; port 465 uses SSL by itself; with `HERMIT_SMTP_HOST=smtp.resend.com` mail goes through Resend's HTTPS API instead, with the password as the API key, because Railway blocks SMTP ports below the Pro plan; Teach, Outbox, "Send me a test e-mail" checks both senders) and `HERMIT_BRAVE_KEY`.

## D. Deploy
Railway builds and starts it. The service is healthy when `/healthz` answers (Railway checks it).

## E. Test first on Railway's own free address (no DNS yet)
Service, Settings, Networking, Generate Domain. Railway gives an address like `something.up.railway.app`. Leave `HERMIT_APP_HOST` and `HERMIT_APP_URL` out of the variables for this test. Open the address: Felixa Master answers. Do steps F and G on it. The customers' app needs its own second name, so it comes in the next step.

## The addresses customers and you use
- Hermit: `https://www.felixahealth.com/hermit/app/` (the door: it asks for the code, then loads the app)
- Phantom: `https://www.felixahealth.com/phantom/app/`
- Downloads: `https://www.felixahealth.com/hermit/downloads/`
- Felixa Master (owner only): `https://www.felixahealth.com/master`

## E2. Your own name for the app (app.)
You do not need to buy a domain. Keep `felixahealth.com` where it is (Squarespace, your website) and add one subdomain, app (the Hermit app), to it. Master and Phantom have no names of their own: they live on the website address (E3 and E4). Nothing about your website changes.
1. Railway: service, Settings, Networking, Custom Domain, add `app.felixahealth.com`. Railway shows a **CNAME** value and a **TXT** value. It needs both.
2. Find where your DNS is kept. The domain was bought at GoDaddy, but its records live wherever its nameservers point. On your Mac run `nslookup -type=NS felixahealth.com`. Names ending in `domaincontrol.com` mean GoDaddy; names that mention Squarespace mean Squarespace.
   - **GoDaddy:** My Products, the domain, DNS, Add New Record. CNAME: Name `app`, Value as Railway shows. TXT: Name and Value exactly as Railway shows, leaving off the `.felixahealth.com` part (GoDaddy adds it).
   - **Squarespace:** Domains, `felixahealth.com`, DNS settings, Add record. Same two records.
   - Never change or delete the existing `@` and `www` records: they keep your Squarespace website working. If a record named `master` or `app` already exists, stop and check it first.
3. Wait. Railway's status changes to a green check and HTTPS appears by itself. DNS can take minutes to a few hours.
4. (Nothing more to add for names.)
5. Add the variables `HERMIT_APP_HOST=app.felixahealth.com` and `HERMIT_APP_URL=https://app.felixahealth.com`. Railway redeploys.
6. Do not remove and re-add a domain without need: Railway can change the value it asks for, and the record must match the newest one.
The Hobby plan allows 2 custom domains per service. Only `app.` is needed now.

## E3. Master at www.felixahealth.com/master (the only Master address)

The website service passes everything under `/master` to Felixa Master. Master lives at `https://www.felixahealth.com/master`, and so do its API, the apps' licence checks and the Mac pipeline. There is no `master.felixahealth.com` any more (see "Retire the old names" below).

1. Make one long random secret (for example `openssl rand -hex 32`).
2. Felixa Master service, Variables: `HERMIT_PROXY_SECRET` = the secret, `HERMIT_PUBLIC_URL` = `https://www.felixahealth.com/master`, `HERMIT_PASSKEY_DOMAIN` = `felixahealth.com`.
3. Website service (Felixa-Hermit), Variables: `HERMIT_PROXY_SECRET` = the same secret, `HERMIT_MASTER_UPSTREAM` = the Master service's own Railway address (Master service, Settings, Networking, the generated `...up.railway.app` domain; for example `https://felixa-hermit-production.up.railway.app`), and `HERMIT_MASTER_ADDRESS` = `https://www.felixahealth.com/master`.
4. Open `https://www.felixahealth.com/master`, sign in, add Face ID again under Settings if your passkey was made before `HERMIT_PASSKEY_DOMAIN` was set.
5. Felixa Master service: `HERMIT_CANONICAL_URL` = `https://www.felixahealth.com/master`. Page visits to any other address of Master go to the website address (308); `/api/...` is never redirected.

## E4. Phantom at www.felixahealth.com/phantom/app/

The website service can pass `/phantom/app/...` to the Phantom app, so Phantom lives on the main address and installs with one tap like Hermit. Phantom itself needs no change. It is on by default. Set `PHANTOM_UPSTREAM` on the website service to the Phantom service's own Railway address (Phantom service, Settings, Networking, the generated `...up.railway.app` domain) so Phantom needs no domain of its own.

1. Website service, Variables: `PHANTOM_UPSTREAM` = the Phantom service's Railway address.
2. Open `https://www.felixahealth.com/phantom/app/`, open a workspace, click through Home, an analysis, Settings and the licence page.
3. Undo: set `PHANTOM_UPSTREAM` = `off` on the website service. A short "opens here once it is switched on" page shows instead.

Each browser keeps its own Phantom workspace per address, so a workspace opened at the old Phantom address does not appear at `www.felixahealth.com/phantom/app/`. Export it first (Phantom, Settings) and import it there.

Face ID on the Hermit app: `https://app.felixahealth.com/login.html` offers "Sign in with a passkey", and after a sign-in with e-mail and password it offers to add one for that device. With `HERMIT_PASSKEY_DOMAIN` = `felixahealth.com` the passkey you made on Master also works there, and the other way round. A passkey made before that variable was set belongs to the old address only: add it again once. Accounts that sign in to Master with an authenticator code (no `HERMIT_NO_2FA`) cannot add a passkey on the Hermit page; add it in Master under Face ID login, where signing in already asked for the code.


## Retire the old names (master. and phantomapp.)
Do this in this order, and test after each step. The website uses the old names behind the scenes until step 3 is done, so removing a domain too early takes Master or Phantom offline.
1. Website service, Variables: `HERMIT_MASTER_UPSTREAM` = Master's Railway address, `PHANTOM_UPSTREAM` = Phantom's Railway address (E3 and E4). Railway redeploys the website.
2. Test: `https://www.felixahealth.com/master/healthz` answers `{"ok": true}`, you can sign in at `https://www.felixahealth.com/master`, and `https://www.felixahealth.com/phantom/app/` opens Phantom's "Opening your workspace" page.
3. Railway, Master service, Settings, Networking: remove the custom domain `master.felixahealth.com`. Phantom service: remove `phantomapp.felixahealth.com`.
4. At your DNS (GoDaddy or Squarespace, E2): delete the `master` and `phantomapp` CNAME records and their TXT records. Leave `@`, `www` and `app` alone.
5. Install Hermit apps and the Mac pipeline use the new address (`www.felixahealth.com/master`); the Mac script `start_training.sh` already does.

## F. First sign-in
Open `https://www.felixahealth.com/master`. In Railway open Deployments, View logs, and find the line "Owner ... created". It holds `secret=` followed by letters. In your authenticator app choose "enter a setup key", use your e-mail as the name and those letters as the key. Sign in with your e-mail, password and the six-digit code. Then delete `HERMIT_OWNER_PASSWORD` from the variables.

## G. First customer
Master, New organization (Trial). Open it, App access shows the address and the code. Fill `deploy/customer/MESSAGE_TO_CUSTOMER.md`, attach `Hermit_Customer_Guide.pdf`, send.

## H. Connect the training lab on your Mac
In the Mac pipeline config set `publish.url` to `https://www.felixahealth.com/master` and keep the value of `HERMIT_INGEST_KEY` in the Mac's environment variable `HERMIT_KEY`. Each training run then appears on the Trained models page (it stays empty until the first run is reported).

## G2. Switch on the licence layer (requests, approvals, trials, e-mails)
Without it the website's request form and the apps' licence checks have nothing to talk to. Add these variables to the Master service (Variables), then redeploy.

| Variable | Value |
|---|---|
| `HERMIT_LICENSE` | `1` |
| `HERMIT_PUBLIC_URL` | `https://www.felixahealth.com/master` (E3) |
| `HERMIT_CONTRIB_ORIGINS` | the pages that call the licence routes, comma separated: `https://www.felixahealth.com,https://app.felixahealth.com` |
| `HERMIT_APP_ORIGINS` | the same two addresses (the owner unlock in the app's Settings needs the app's address here) |
| `HERMIT_APP_LINK` | where a customer opens Hermit, for the approval mail: `https://www.felixahealth.com/hermit/app/` |
| `HERMIT_PHANTOM_APP_LINK` | where a customer opens Phantom: `https://www.felixahealth.com/phantom/app/` (step E4). Left empty, the approval mail uses the same address. |
| `HERMIT_MASTER_EMAIL` | where your notices go (new requests, locks, removal requests) |
| `HERMIT_TRIAL_DAYS`, `HERMIT_DEFAULT_LIMITS` | optional: trial length (14) and caps per 7, 30 and 365 days (`10,30,200`) |

E-mail: set the `HERMIT_SMTP_*` variables of step C. Until they are set every mail waits in the outbox (Teach, Data) and nothing is sent, so a customer never receives an approval.

**How a trial works.** Self sign-up is on by default: a person who signs up gets a trial of `HERMIT_TRIAL_DAYS` at once. After those days the licence locks, in the app and at the app address, unless a payment (paid-until date) was recorded. The switch is under Manage Access, Settings for new organizations, and an organization can be suspended there at any time. A request through the website form creates nothing until you approve it in Licences.

## G3. Test before the first customer
1. On your phone on mobile data (not your Wi-Fi), open `https://www.felixahealth.com`, press Request access, choose a function or two and send. You get the notice e-mail.
2. In Master, Manage Access, approve it (choose a plan: trial, billing every 30, 60 or 90 days, 6 months, a year, or one time use; then the functions and caps). The approval mail reaches a second address of yours and its link opens the app.
3. Open the app from that link: it shows the trial and the caps; run one analysis.
4. In Master, open the organization (Organizations button, top bar): change a function and a cap, and in its Manage Access folder change the plan; the app follows at its next licence check.
5. In its Manage Access folder press Pause access: the app locks. Lift the pause: the app opens again.
6. Ask for removal in the app's Settings, Danger zone: the notice arrives. Remove the test organization in Master.
Run `python3 owner-dashboard/check_setup.py --dashboard https://www.felixahealth.com/master` and read every line first.

## Know before customers use it
- **The reader.** There is no Ollama on Railway, so reads use the word rules, which are far weaker on escalation points (`docs/STATUS_TEACH_AND_ACCURACY_2026-11-30.md`). This is fine to look around and test. For customers, reach Ollama on your Mac first (the Cloudflare link below) or tell customers it is a preview. With `HERMIT_READER=ollama` reads are refused instead of falling back.
- **One copy only.** Do not scale the service to more than one replica: the database is a single file and the gateway keeps some state in memory.
- **Backups.** Nothing backs up the volume yet. Check the volume's backup option in Railway (not verified for your plan) and keep a copy of the vault key.
- **Visitor addresses.** `HERMIT_TRUST_PROXY=1` makes Master read each visitor's address from Railway's proxy. After the first deploy, sign in wrongly twice from your phone and then from your laptop: if the second device is also locked, tell me.
- **Cost.** The Hobby plan is $5 a month and includes $5 of usage. One small always-on service often fits inside it (my estimate; watch Usage in the first week).
- **Not tested here:** the Railway build itself and the platform's domains. The container's start script, the engine, the dashboard, the gateway and the first-owner step were run together on a copy laid out like the image.

## Updating
Push to the branch. Railway rebuilds and swaps in the new version.

## Link Ollama on your Mac to Railway (Cloudflare Tunnel, free)
Railway has no Ollama. A Cloudflare Tunnel with Cloudflare Access gives it a protected road to the Ollama on your Mac, so the Hermit engine is on and the models you train on the Mac are the ones that read.

1. **Mac:** a tunnel (`hermit-ollama`) exposes `ollama.felixa.download` as `tcp://127.0.0.1:11434`. It starts at login (`~/Library/LaunchAgents/com.felixa.hermit-ollama-tunnel.plist`).
2. **Cloudflare Zero Trust:** an Access application on that address, with a service token as its only policy.
3. **Railway > Felixa Master > Variables:** `CF_OLLAMA_HOST`, `CF_ACCESS_CLIENT_ID`, `CF_ACCESS_CLIENT_SECRET` (enter the secret yourself, never in chat). Redeploy.
4. Felixa Master shows the Hermit engine tile green when the Mac is awake and Ollama is open.

How it works: `railway/start.sh` runs `cloudflared access tcp`, which makes 127.0.0.1:11434 inside the container lead to the Mac.
