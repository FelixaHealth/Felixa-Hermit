import { svgEl } from './dom.js';
import { TYPE_PATH } from './types.js';

const c = (cx, cy, r) => `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0z`;
const P = {
  upload: 'M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3',
  clock: c(12, 12, 9) + 'M12 7v5l3 2',
  settings: c(12, 12, 3) + 'M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z',
  layers: 'M12 3l9 5-9 5-9-5 9-5zM3 13l9 5 9-5',
  sliders: 'M4 6h8M18 6h2M4 12h2M12 12h8M4 18h10M20 18h0' + c(15, 6, 2.2) + c(9, 12, 2.2) + c(17, 18, 2.2),
  cpu: 'M7 7h10v10H7zM10 10h4v4h-4zM9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3',
  compass: c(12, 12, 9) + 'M15.5 8.5l-2 5-5 2 2-5z',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  'arrow-right': 'M5 12h14M13 6l6 6-6 6',
  'arrow-left': 'M19 12H5M11 6l-6 6 6 6',
  'arrow-up': 'M12 19V5M6 11l6-6 6 6',
  chevron: 'M9 6l6 6-6 6',
  sun: c(12, 12, 4) + 'M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4',
  moon: 'M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z',
  help: c(12, 12, 9) + 'M9.6 9.2a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1.1 1-1.1 1.7M12 17h.01',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6',
  refresh: 'M20 11a8 8 0 0 0-14.5-4M4 4v4h4M4 13a8 8 0 0 0 14.5 4M20 20v-4h-4',
  shield: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z',
  alert: 'M12 3l10 18H2zM12 10v4.5M12 17.6h.01',
  download: 'M12 4v12M7 11l5 5 5-5M5 20h14',
  printer: 'M7 8V3h10v5M7 17H5a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-2M7 14h10v7H7z',
  search: c(11, 11, 7) + 'M20 20l-4-4',
  x: 'M6 6l12 12M18 6L6 18',
  info: c(12, 12, 9) + 'M12 11v6M12 7.5h.01',
  lock: 'M5 11h14v9H5zM8 11V8a4 4 0 0 1 8 0v3',
  file: 'M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8zM14 3v5h5M9 13h6M9 17h6',
  edit: 'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4',
  users: 'M16 20v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M21 20v-1a4 4 0 0 0-3-3.9M16 4.1a3.5 3.5 0 0 1 0 6.8',
  message: 'M4 5h16v11H9l-5 4z',
  bars: 'M5 20V12M12 20V5M19 20V9',
  trend: 'M3 17l6-6 4 4 8-8M15 7h6v6',
  chat: 'M4 5h11v8H9l-3 3v-3H4zM17 9h3v8h-2v3l-3-3h-5v-2',
  sparkle: 'M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z',
  briefcase: 'M3 8h18v12H3zM9 8V5h6v3M3 13h18',
  heart: 'M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z',
  landmark: 'M3 21h18M5 21V10M19 21V10M9 21V10M15 21V10M2 10l10-6 10 6z',
  headset: 'M4 14v-2a8 8 0 0 1 16 0v2M4 14h3v5H5a1 1 0 0 1-1-1zM20 14h-3v5h2a1 1 0 0 0 1-1zM19 19v1a2 2 0 0 1-2 2h-3',
  menu: 'M4 6h16M4 12h16M4 18h16',
  flag: 'M6 21V4h12l-2.5 4.5L18 13H6',
  grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
  zap: 'M13 2L4 14h7l-1 8 9-12h-7z',
  cloud: 'M7 18a4 4 0 0 1-.5-8 5.5 5.5 0 0 1 10.6 1.3A3.4 3.4 0 0 1 17 18z',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z' + c(12, 12, 3),
  play: 'M7 4l13 8-13 8z',
  filter: 'M3 5h18l-7 8v6l-4 2v-8z',
  tune: 'M4 7h16M7 12h10M10 17h4',
  circle: c(12, 12, 9),
  target: c(12, 12, 9) + c(12, 12, 5) + c(12, 12, 1),
  send: 'M4 12l16-8-6 16-2-7z',
  terminal: 'M4 5h16v14H4zM8 10l3 2-3 2M13 15h3',
  megaphone: 'M3 11v3l12 5V6zM15 8c3 0 4 2 4 3.5S18 15 15 15M6 14l1.5 5',
  fork: 'M12 4v6M12 10l-6 6M12 10l6 6M6 16v4M18 16v4',
  userx: 'M16 20v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M17 8l4 4M21 8l-4 4',
  star: 'M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z',
  press: 'M3 12h7M21 12h-7M7 8l3 4-3 4M17 8l-3 4 3 4',
  link: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
  crown: 'M3 18h18M4 18l-1-10 5 4 4-7 4 7 5-4-1 10z',
  flame: 'M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-2 1-3 2-4 0 2 1 3 2 3 0-3-1-5 1-9z',
  eyeoff: 'M3 3l18 18M10.6 6.2A9 9 0 0 1 12 6c6 0 10 6 10 6a17 17 0 0 1-3.2 3.9M6.6 7.6C4 9.4 2 12 2 12s4 7 10 7a9 9 0 0 0 3.4-.7',
  minus: 'M6 12h12',
  plus: 'M12 6v12M6 12h12',
};
for (const [k, v] of Object.entries(TYPE_PATH)) P[`ty-${k}`] = v;     // the step types: ty-pull, ty-push, ty-ask ...

// The picture for a step type (see types.js). Always paired with the type's word.
export const typeIcon = (type, cls) => icon(`ty-${type}`, cls);

export function icon(name, cls) {
  return svgEl('svg', {
    viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': '1.8',
    'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true', focusable: 'false', class: cls || null,
  }, svgEl('path', { d: P[name] || P.circle }));
}

// Five-bar glyph: the second cue (shape) next to the level name. Filled bars = level.
export function levelGlyph(level) {
  const rects = [];
  for (let i = 0; i < 5; i++) {
    const hgt = 4 + i * 3;
    rects.push(svgEl('rect', { x: i * 4, y: 16 - hgt, width: 3, height: hgt, rx: 1, class: i < level ? 'on' : null }));
  }
  return svgEl('svg', { viewBox: '0 0 19 16', class: 'glyph', 'aria-hidden': 'true', focusable: 'false' }, ...rects);
}

export function hydrateIcons(root = document) {
  root.querySelectorAll('[data-icon]').forEach((n) => { n.replaceWith(icon(n.dataset.icon)); });
}
