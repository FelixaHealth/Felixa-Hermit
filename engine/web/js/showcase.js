// The built-in demo result: one made-up chat (a cybersecurity firm, an after-hours incident and a closed channel) read by the real pipeline, saved as web/demo/showcase_result.json
// (made by evals/build_demo_snapshot.py). Until the first real analysis runs it stands in for the result on every page, so each page shows what it can do. The first real run replaces it,
// and nothing of it is ever listed as a real analysis. In memory only. The fake backend of the page tests does not show it unless the address has &demo=1.
import { h } from './dom.js';
import { icon } from './icons.js';
import { S } from './state.js';
import { MOCK } from './api.js';
import { hasRealRuns } from './workplace_runs.js';

let cache = null;
export const showcaseOn = () => !MOCK || new URLSearchParams(location.search).get('demo') === '1';
export const isShowcase = (R) => !!(R && R.demo);
export async function loadShowcase() {
  if (!showcaseOn()) return null;
  if (cache) return cache;
  try { const res = await fetch('demo/showcase_result.json', { credentials: 'same-origin' }); if (res.ok) cache = await res.json(); } catch { /* no demo: the pages say there is no analysis */ }
  return cache;
}
// With no result, no run going on, no chat added and no real analysis, the demo is the result of the page.
export function adoptShowcase() {
  if (!cache || !showcaseOn() || S.result || S.running || S.upload || hasRealRuns()) return false;
  S.result = cache; S.jobId = null; return true;
}
export function showcaseBanner(ctx) {
  return h('div', { class: 'demo-banner no-print', role: 'status' }, icon('sparkle'),
    h('span', null, h('b', null, 'Demo results. '), 'A made-up chat shows what each page can do. Your own analysis replaces it.'),
    h('button', { class: 'btn btn-sm', type: 'button', 'data-demo-start': '', on: { click: () => ctx.go('upload') } }, icon('upload'), 'Start an analysis'));
}
