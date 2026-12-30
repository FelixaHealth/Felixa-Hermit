/* Test helper (node). Loads the real teach.js and teach_play.js in a sandbox and prints, for each scenario, the request bodies the desktop screen sends
   and the bodies Play sends for the same chat and the same final marks. Usage: node play_parity.js <teach.js> <teach_play.js> <scenarios.json> */
const vm = require("vm"), fs = require("fs");
const [, , teachJs, playJs, scen] = process.argv;
const scenarios = JSON.parse(fs.readFileSync(scen, "utf8"));
const posts = [];
const app = { addEventListener() {}, removeAttribute() {}, setAttribute() {}, getAttribute() {}, scrollTop: 0, scrollIntoView() {}, focus() {}, classList: { toggle() {}, remove() {} }, style: { setProperty() {} }, innerHTML: "" };
const sandbox = {
  document: { addEventListener() {}, querySelector: () => app, querySelectorAll: () => [], getElementById: () => null, documentElement: { setAttribute() {}, removeAttribute() {}, classList: { toggle() {}, remove() {} } }, body: { classList: { toggle() {}, remove() {} } } },
  window: { matchMedia: () => ({ matches: false }), scrollTo() {}, addEventListener() {}, scrollY: 0 }, localStorage: { getItem: () => null, setItem() {} }, location: { hash: "#rate" }, history: { replaceState() {} },
  navigator: {}, console, confirm: () => true, setInterval() {}, clearInterval() {},
  TeachLab: { isDark: () => false, toggleTheme() {}, open: async () => {}, html: () => "", wire() {} }, TeachDash: { body: () => "", wire() {} }, TeachResults: { html: () => "", wire() {}, open: async () => {} }, TeachData: { html: () => "", wire() {}, open: async () => {} },
  UI: new Proxy({}, { get: () => () => "" }),
  fetch: (path, opt) => {
    if (!opt) return path.includes("/me") ? new Promise(() => {}) : Promise.resolve({ ok: true, status: 200, json: async () => (path.includes("/next") ? { item: null, progress: {} } : { items: [], patterns: [], progress: {} }) });
    posts.push({ path: path.split("?")[0], body: JSON.parse(opt.body) });
    return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true, progress: {} }) });
  },
};
sandbox.window.document = sandbox.document;
const ctx = vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(teachJs, "utf8"), ctx);
vm.runInContext(fs.readFileSync(playJs, "utf8"), ctx);
(async () => {
  const out = [];
  for (const sc of scenarios) {
    ctx.item = sc.item; ctx.marks = sc.marks;
    // desktop: the rater's final marks are reached through the buttons: reader a is right, reader b is right, or "mark it myself" then Save
    posts.length = 0;
    await vm.runInContext(`(async () => {
      S.view = "play"; S.it = item; S.classic = false; S.busy = false; S.review = true; S.cur = {}; S.touched = {}; S.pick = false; S.t0 = Date.now();
      const own = playOwn(marks);
      for (const step of [0, 1]) {
        S.cur = {}; S.pick = false; S.own = fresh();
        if (sameBlock(own, S.it.a, step) ) await answer(step, "a");
        else if (sameBlock(own, S.it.b, step)) await answer(step, "b");
        else { startPick(step); S.own = JSON.parse(JSON.stringify(own)); await answer(step, "n"); }
      }
    })()`, ctx);
    const desktop = posts.filter((p) => p.path.endsWith("/answer")).map((p) => ({ ...p.body, ms: 0 }));
    // play: exactly what finish() sends
    const play = vm.runInContext(`[0, 1].map((step) => { const [v, o] = blockChoice(step, playOwn(marks), item); return answerBody(item.id, step, v, o, 0); })`, ctx);
    let pats = null;
    if (sc.pat !== undefined) {     // the pattern step: the desktop screen's savePattern against Play's playPatternValue and the shared patternBody
      ctx.pat = sc.pat; posts.length = 0;
      await vm.runInContext(`(async () => { S.it = item; S.busy = false; S.review = true; S.t0 = Date.now(); await savePattern(pat.length ? [...pat] : "none"); })()`, ctx);
      const d = posts.filter((p) => p.path.endsWith("/pattern")).map((p) => ({ ...p.body, ms: 0 }));
      const pl = vm.runInContext(`patternBody(item.id, playPatternValue(pat), 0)`, ctx);
      pats = { desktop: d, play: [pl] };
    }
    out.push({ name: sc.name, desktop, play, pats });
  }
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
