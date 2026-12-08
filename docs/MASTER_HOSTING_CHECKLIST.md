# Putting the Master on a public address: checklist

The Master is the dashboard you already run. It has two faces.

- **The dashboard** (sign-in with password and authenticator code): you only. It stays private even on a public address.
- **The licence routes** (`/api/license/...`): the Hermit and Phantom apps and the request forms call these. Customers never see this address. They only see the app, the form and the e-mails.

An app on a customer's device cannot reach a Master that runs only on your own computer, so the Master needs an address that stays up. This is the whole reason for hosting it.

## What you decide (nothing here is built yet)

1. **Where it runs.** One small container host is enough (Fly.io, Railway, Render, or a plain virtual server). The Master uses Python's standard library only and needs one volume. It does not need a GPU, Ollama or the engine for licences, trials, requests, the ledger or e-mails.
2. **The address.** A name you control, for example `master.felixahealth.com`. A quick tunnel changes its address on every start, so it cannot serve customers.
3. **Outgoing e-mail.** The SMTP details of a mail service (Gmail with an app password works for a start; a transactional service is steadier). Without them every mail waits in the outbox and nothing is sent.
4. **The two app links** that go into the approval mail: where a customer opens Hermit, and where a customer opens Phantom.

## Steps

1. Build and run (details in `owner-dashboard/DEPLOY.md`):
   `docker build -t felixa-hermit owner-dashboard`, one volume mounted at `/data`, port 8810.
2. Put HTTPS in front. Most hosts do this for you. `HERMIT_SECURE=1` is already set in the image and needs HTTPS.
3. Set these variables on the host (the host's secret store, never the repository):

   | Variable | Value |
   |---|---|
   | `HERMIT_LICENSE` | `1` (switches the licence layer on) |
   | `HERMIT_PUBLIC_URL` | the Master address, `https://master.example.com` |
   | `HERMIT_APP_ORIGINS` | the addresses that host the apps, comma separated (the Settings unlock for the Felixa owner needs the app's address here) |
   | `HERMIT_CONTRIB_ORIGINS` | the same addresses plus any website page that hosts a request form |
   | `HERMIT_APP_LINK` | where a customer opens Hermit |
   | `HERMIT_PHANTOM_APP_LINK` | where a customer opens Phantom |
   | `HERMIT_MASTER_EMAIL` | the address that receives your notices |
   | `HERMIT_SMTP_HOST`, `HERMIT_SMTP_PORT`, `HERMIT_SMTP_USER`, `HERMIT_SMTP_PASS`, `HERMIT_SMTP_TLS` | your mail service |
   | `HERMIT_CLIENT_IP_HEADER` | the header your host uses for the visitor's address (for example `X-Real-IP`), so the per-address limits count visitors and not the proxy |
   | `HERMIT_SECRET`, `HERMIT_INGEST_KEY` | long random strings; keep a copy in your password manager |
   | `HERMIT_TRIAL_DAYS`, `HERMIT_DEFAULT_LIMITS` | optional; trial length and the caps per 7, 30 and 365 days |

4. Create yourself as the owner: `docker exec -it <container> python3 manage.py create-owner you@company.com`. Scan the authenticator code.
5. Back up the `/data` volume on a schedule. It holds the database, the ledger, the keys and the outbox.
6. Run `python3 owner-dashboard/check_setup.py --dashboard https://master.example.com` and read every line.

## Test before any customer sees it

1. Open the request form from a phone on mobile data (not your Wi-Fi). Send a request. The notice reaches you by e-mail.
2. Approve it in the Master. The approval mail reaches a second address you own, and the link in it opens the app.
3. Open the app from that link. It shows the trial and the caps.
4. Suspend the organisation. The app locks at its next check. Reopen it.
5. Press Request removal in the app's Danger zone. Notice arrives. Remove the test organisation in the Master.

## Risks to know

- **A copy of the app that bypasses approval.** The app copy on Railway (`app.felixahealth.com`) opens without an approval link. Point the apps at the Master and serve the app only from `HERMIT_APP_LINK`, or put the Master's licence check in front of every copy.
- **The Phantom repository** is public, the Hermit one is private. Phantom is merged into Hermit later, so keep the licence code only in the private repository.
- **The website certificate error** on `www.felixahealth.com` makes the request form look broken to customers. Fix the certificate before you publish the form link.
- **Backups.** Without a volume backup, one lost disk loses the ledger. The ledger is the money record.
