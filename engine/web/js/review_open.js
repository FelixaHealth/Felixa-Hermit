// Opens the Review section (the menu item), on one item if asked: an exchange of the Escalation page (E001) or a match of the High Risk page (S001). A leaf module, so that any page can use it.
import { S } from './state.js';

export function openReview(itemId, from) {                                   // `from`: the button that was pressed, so that closing Review gives the focus back to it
  S.reviewFocus = itemId || ''; S.reviewFrom = from || null;
  const b = document.getElementById('btn-teach');
  if (b && !b.hidden) { b.click(); return; }
  import('./ui.js').then((m) => m.toast('Review is switched off on this server, so there is nothing to open.')).catch(() => { /* no toast */ });
}
