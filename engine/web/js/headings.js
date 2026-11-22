// Headings never skip a level. A note title is an h3, and on some steps (Review, Engine, Results with a note) it sits right under the page title (h1), so it becomes an h2 there.
// Only the tag changes: the text, the id, the classes and every other attribute stay, so the page looks the same and a screen reader's list of headings has no gaps.
export function fixHeadings(root) {
  let prev = 0, changed = 0;
  for (let el of [...root.querySelectorAll('h1, h2, h3, h4, h5, h6')]) {
    const want = Number(el.tagName[1]), level = prev === 0 ? want : Math.min(want, prev + 1);
    if (level !== want) {
      const n = document.createElement(`h${level}`);
      for (const a of el.attributes) n.setAttribute(a.name, a.value);
      n.append(...el.childNodes);
      el.replaceWith(n);
      el = n; changed++;
    }
    prev = level;
  }
  return changed;
}
// Checks again after the page is drawn or changed (a note can arrive later, for example when the server has answered).
export function watchHeadings(root) {
  if (!root || typeof MutationObserver === 'undefined') return;
  let queued = false;
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; fixHeadings(root); }); } }).observe(root, { childList: true, subtree: true });
  fixHeadings(root);
}
