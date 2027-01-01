/* The rater's way in: the invitation link signs in once, then Face ID or a fingerprint, or a code sent by e-mail. */
const $ = (id) => document.getElementById(id);
const token = new URLSearchParams(location.search).get("t") || "";
const fail = (m) => { $("err").textContent = m; $("err").hidden = false; };
const b64 = { enc: (b) => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""), dec: (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0)) };
async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), credentials: "same-origin" });
  let d = {}; try { d = await r.json(); } catch (e) { /* no body */ }
  if (!r.ok) throw new Error(d.error || "Something went wrong");
  return d;
}
async function run(btn, fn) { btn.disabled = true; $("err").hidden = true; try { await fn(); } catch (e) { fail(e.message); } finally { btn.disabled = false; } }
const go = () => { location.href = "research.html"; };

async function setUp() {
  const o = await post("api/passkey/register/options", {});
  const cred = await navigator.credentials.create({ publicKey: { ...o, challenge: b64.dec(o.challenge), user: { ...o.user, id: b64.dec(o.user.id) }, excludeCredentials: o.excludeCredentials.map((c) => ({ ...c, id: b64.dec(c.id) })) } });
  await post("api/passkey/register", { ticket: o.ticket, id: cred.id, clientDataJSON: b64.enc(cred.response.clientDataJSON), attestationObject: b64.enc(cred.response.attestationObject), label: "This device" });
  go();
}
async function faceSignIn() {
  const o = await post("api/passkey/login/options", {});
  const cred = await navigator.credentials.get({ publicKey: { challenge: b64.dec(o.challenge), rpId: o.rpId, userVerification: "required", timeout: o.timeout } });
  const r = cred.response;
  await post("api/passkey/login", { ticket: o.ticket, id: cred.id, clientDataJSON: b64.enc(r.clientDataJSON), authenticatorData: b64.enc(r.authenticatorData), signature: b64.enc(r.signature) });
  go();
}
async function hasFace() {
  try { return !!window.PublicKeyCredential && await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable() && (await (await fetch("api/passkey/available")).json()).enabled; } catch (e) { return false; }
}

$("join").addEventListener("click", () => run($("join"), async () => {
  await post("api/asclepios/join/use", { token });
  history.replaceState(null, "", "join.html");
  if (!(await hasFace())) return go();
  $("join").hidden = true; $("setup").hidden = $("skip").hidden = false; $("title").textContent = "One step";
}));
$("setup").addEventListener("click", () => run($("setup"), setUp));
$("pwlink").addEventListener("click", () => { try { sessionStorage.setItem("hermit.next", "research.html"); } catch (e) { /* lands on the start page */ } });
$("face").addEventListener("click", () => run($("face"), faceSignIn));
$("f1").addEventListener("submit", (e) => { e.preventDefault(); run(e.submitter, async () => {
  await post("api/asclepios/join/code", { email: $("email").value.trim() });
  $("f1").hidden = true; $("f2").hidden = false; $("who").textContent = "If you are invited, a code is on its way to your e-mail."; $("code").focus();
}); });
$("f2").addEventListener("submit", (e) => { e.preventDefault(); run(e.submitter, async () => { await post("api/asclepios/join/verify", { email: $("email").value.trim(), code: $("code").value.trim() }); go(); }); });

(async () => {
  if (!token) { $("signin").hidden = false; $("face").hidden = !(await hasFace()); return; }
  try { const d = await post("api/asclepios/join/look", { token }); $("title").textContent = "Welcome"; $("who").textContent = d.email; $("join").hidden = false; }
  catch (e) { fail(e.message); $("signin").hidden = false; }
})();
