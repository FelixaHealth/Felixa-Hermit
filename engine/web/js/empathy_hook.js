// The two calls the navigation makes to the Empathy window (empathy.js), and nothing else about it.
// The window is built by empathy.js. It tells the rest of the page how to reach it with one object, window.PTB_EMPATHY = { refresh(result, partial), close(returnFocus) }.
// Until it does (or when it is a version that does not), the same two functions are looked up in the module itself, one time, when they are first needed. Without a page (node) nothing happens.
const registry = () => (typeof globalThis !== 'undefined' && globalThis.PTB_EMPATHY && typeof globalThis.PTB_EMPATHY === 'object' ? globalThis.PTB_EMPATHY : null);
const later = (name, args) => { import('./empathy.js').then((m) => { if (typeof m[name] === 'function') m[name](...args); }).catch(() => { /* no window to reach */ }); };

// The result under the window changed (the AI finished, was stopped or failed): the window is drawn again from it, or closes when it has nothing to show.
export function empathyRefresh(result, partial) {
  if (typeof document === 'undefined') return;
  if (!result) { empathyClose(); return; }                              // no result: nothing to show
  const r = registry();
  if (r && typeof r.refresh === 'function') r.refresh(result, !!partial); else later('refreshEmpathy', [result, !!partial]);
}
// The result went away (a new chat, Start over, another result is shown): the window closes.
export function empathyClose() {
  if (typeof document === 'undefined') return;
  const r = registry();
  if (r && typeof r.close === 'function') r.close(false); else later('closeEmpathy', [false]);
}
