'use strict';

// Helpers used by both the generator (app.js) and the archetype view (archetypes.js).

const $ = (id) => document.getElementById(id);

const COLORS = {
  access: { fill: '#dbe9f8', border: '#3b6ea8' },
  lock: { fill: '#f6d0cf', border: '#b23a36' },
  key: { fill: '#d5ecd1', border: '#3c8a36' },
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
