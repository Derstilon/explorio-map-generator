'use strict';

// Helpers used by both the generator (app.js) and the archetype view (archetypes.js).

const $ = (id) => document.getElementById(id);

const COLORS = {
  access: { fill: '#dbe9f8', border: '#3b6ea8' },
  lock: { fill: '#f6d0cf', border: '#b23a36' },
  key: { fill: '#d5ecd1', border: '#3c8a36' },
  trap: '#d11f1a', // outline of a trap key
  guard: '#1f2328', // dashed ring around a guarded key
  added: { fill: '#f59e0b', border: '#92400e' }, // what a complexity adds
};

function legendItem(swatchClass, color, text, fill) {
  const item = document.createElement('div');
  item.className = 'legend-item';
  const swatch = document.createElement('span');
  swatch.className = `swatch ${swatchClass}`;
  swatch.style.borderColor = color;
  if (fill) swatch.style.background = fill;
  const label = document.createElement('span');
  label.textContent = text;
  item.append(swatch, label);
  return item;
}

// Links between the views keep the other view's parameters: each view saves its URL hash when it is left.
function linkViews(current) {
  window.addEventListener('pagehide', () => sessionStorage.setItem(`view:${current}`, location.hash));
  // pageshow also fires when back/forward restores the page from memory
  window.addEventListener('pageshow', () => document.querySelectorAll('#views a[data-view]').forEach((link) => {
    if (link.dataset.view === current) link.setAttribute('aria-current', 'page');
    else link.hash = sessionStorage.getItem(`view:${link.dataset.view}`) || '';
  }));
}
