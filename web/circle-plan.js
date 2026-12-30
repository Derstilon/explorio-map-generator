'use strict';

// Circle plan of a graph with one lock, as SVG. Every area is a circle, and the lock is the point where the circle
// of the area in front of it touches the circle of the area behind it. Of two areas behind one lock, the fail area is a
// smaller circle inside the other, touching it at the lock too. Keys lie on the circle of their area. The area's own
// marker sits across from the lock, or in the middle when the circle holds nothing but the lock. A bypass lock is drawn
// like a passage, from the area it stands in to the area it opens.

const PLAN = {
  front: 110, behind: 90, behindEmpty: 64, outer: 110, outerWide: 180, inner: 58, // circle radii
  area: 25, lock: 20, key: 11, clueHole: 4, changedHole: 6, trapCore: 7, // marker sizes
  lineHeight: 16,
};

function svgElement(tag, attributes = {}, text) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

const along = (from, angle, distance) => ({ x: from.x + distance * Math.cos(angle), y: from.y + distance * Math.sin(angle) });

// Circles and marker positions, with the lock at the origin.
function planLayout({ nodes, edges }) {
  const lock = nodes.find((node) => node.type === 'lock' && !node.bypass);
  const reaches = (source) => edges.filter((edge) => edge.mode === 'access' && edge.source === source)
    .map((edge) => nodes.find((node) => node.id === edge.target));
  const front = nodes.find((node) => node.type === 'access' && reaches(node.id).includes(lock));

  // Everything else on a circle alternates between its two sides, evenly spread between the lock and the area marker.
  function circle(area, centre, radius, firstSide, markerInMiddle = false) {
    const items = reaches(area.id).filter((node) => node.type !== 'lock');
    const toLock = Math.atan2(-centre.y, -centre.x);
    const keys = items.map((node, index) => {
      const onSide = Math.ceil((items.length - (index % 2)) / 2);
      const angle = toLock + (index % 2 ? -firstSide : firstSide) * ((Math.floor(index / 2) + 1) / (onSide + 1)) * Math.PI;
      return { node, angle, ...along(centre, angle, radius) };
    });
    const marker = markerInMiddle && !items.length ? centre : along(centre, toLock + Math.PI, radius);
    return { area, centre, radius, keys, marker };
  }

  const behind = reaches(lock.id);
  const inner = behind.length > 1
    ? behind.find((area) => area.outcome === 'fail') || behind.at(-1) : null;
  const radius = (area) => {
    // a key on the inner circle needs room above it for its label
    if (behind.length > 1) return area === inner ? PLAN.inner : reaches(inner.id).length ? PLAN.outerWide : PLAN.outer;
    return reaches(area.id).length ? PLAN.behind : PLAN.behindEmpty;
  };
  return {
    lock,
    front: circle(front, { x: -PLAN.front, y: 0 }, PLAN.front, -1),
    behind: behind.map((area) => circle(area, { x: radius(area), y: 0 }, radius(area), 1, behind.length === 1 || area === inner)),
  };
}

// Locks in a row (only the complexity schematics have them): area, lock, area, lock, area, and so on, left to right. The
// first lock is at the origin, and each middle circle holds its marker in the middle.
function chainLayout({ nodes, edges }) {
  const byId = Object.fromEntries(nodes.map((node) => [node.id, node]));
  // a side lock is drawn as a passage, not as part of the row
  const access = edges.filter((edge) => edge.mode === 'access' && byId[edge.target].type !== 'key'
    && !byId[edge.source].bypass && !byId[edge.target].bypass);
  const into = (id) => byId[access.find((edge) => edge.target === id)?.source];
  const from = (id) => byId[access.find((edge) => edge.source === id)?.target];
  const row = [nodes.find((node) => node.type === 'lock' && !node.bypass && !into(into(node.id).id))];
  while (from(from(row.at(-1).id).id)) row.push(from(from(row.at(-1).id).id));
  const half = 130;
  const end = 2 * half * (row.length - 1);
  const circle = (area, centre, radius, marker) => ({
    area, centre, radius, marker,
    // at most two keys: one on top of the circle, one at the bottom
    keys: edges.filter((edge) => edge.source === area.id && byId[edge.target].type === 'key').map((edge, index) => {
      const angle = index ? Math.PI / 2 : -Math.PI / 2;
      return { node: byId[edge.target], angle, ...along(centre, angle, radius) };
    }),
  });
  return {
    locks: row.map((node, index) => ({ node, x: 2 * half * index })),
    circles: [
      circle(into(row[0].id), { x: -PLAN.front, y: 0 }, PLAN.front, { x: -2 * PLAN.front, y: 0 }),
      ...row.slice(1).map((node, index) => {
        const centre = { x: 2 * half * index + half, y: 0 };
        return circle(into(node.id), centre, half, centre);
      }),
      circle(from(row.at(-1).id), { x: end + PLAN.behind, y: 0 }, PLAN.behind, { x: end + 2 * PLAN.behind, y: 0 }),
    ],
  };
}

function textLines(lines, x, y, anchor) {
  const text = svgElement('text', { x, y, 'text-anchor': anchor });
  lines.forEach((line, index) => text.append(
    svgElement('tspan', { x, dy: index ? PLAN.lineHeight : 0, class: index ? 'minor' : 'major' }, line)));
  return text;
}

function keyMarker({ node, angle, x, y }, labels) {
  const kind = `${node.key_type === 'CLUE' ? ' clue' : ''}${node.trap ? ' trap' : ''}${node.added ? ' added' : ''}${node.changed ? ' changed' : ''}${node.new_guard ? ' new-guard' : ''}`;
  const group = svgElement('g', { class: `plan-key${kind}`, 'data-id': node.id });
  const size = PLAN.key;
  group.append(svgElement('circle', { cx: x, cy: y, r: size }));
  if (node.key_type === 'CLUE') group.append(svgElement('circle', { class: 'hole', cx: x, cy: y, r: node.changed ? PLAN.changedHole : PLAN.clueHole }));
  if (node.guarded) group.prepend(svgElement('circle', { class: 'guard', cx: x, cy: y, r: size + 5 }));
  if (node.trap) group.append(svgElement('circle', { class: 'core', cx: x, cy: y, r: PLAN.trapCore }));
  // The label goes outside the circle, on the side the key faces.
  const [dx, dy] = [Math.cos(angle), Math.sin(angle)];
  const anchor = dx > 0.6 ? 'start' : dx < -0.6 ? 'end' : 'middle';
  const labelX = x + (anchor === 'middle' ? 0 : dx * (size + 8));
  const height = (labels.length - 1) * PLAN.lineHeight;
  const labelY = anchor !== 'middle' ? y + 5 - height / 2 : dy < 0 ? y - size - 8 - height : y + size + 18;
  group.append(textLines(labels, labelX, labelY, anchor));
  return group;
}

function lockMarker(id, x = 0, added = false, guarded = false, y = 0, named = false) {
  const size = PLAN.lock;
  const group = svgElement('g', { class: `plan-lock${added ? ' added' : ''}`, 'data-id': id, transform: `translate(${x} ${y})` });
  const diamond = (half) => `M0,${-half}L${half},0L0,${half}L${-half},0z`;
  group.append(svgElement('path', { d: diamond(size) }));
  // under the diamond, and filled so that no line runs through the gap between them
  if (guarded) group.prepend(svgElement('path', { class: 'guard', d: diamond(size + 7) }));
  if (named) group.append(svgElement('text', { y: 5, 'text-anchor': 'middle', class: 'lock-id' }, id));
  return group;
}

function areaMarker({ area, marker, centre }, hasPassage = false) {
  const group = svgElement('g', { class: `plan-area ${area.outcome || ''}${area.added ? ' added' : ''}`, 'data-id': area.id });
  group.append(svgElement('circle', { cx: marker.x, cy: marker.y, r: PLAN.area }));
  group.append(svgElement('text', { x: marker.x, y: marker.y + 5, 'text-anchor': 'middle', class: 'major' }, area.id));
  const tag = area.bait ? 'dead end' : area.outcome;
  if (tag) {
    // under a marker in the middle, or above it when a passage arrives from below; beside one on the circle, on the inside
    const at = marker === centre ? { x: marker.x, y: marker.y + (hasPassage ? -PLAN.area - 6 : PLAN.area + 14), 'text-anchor': 'middle' }
      : { x: marker.x - PLAN.area - 7, y: marker.y + 5, 'text-anchor': 'end' };
    group.append(svgElement('text', { ...at, class: 'minor' }, tag));
  }
  return group;
}

const PASSAGE_NAMES = { returns: 'one-way back', secret: 'secret passage', bypass: 'side lock', way: 'longer way' };
const SECRET_FROM = { outside: 'secret from outside', both: 'secret from both sides' };

// A way back, a secret passage or a bypass lock: a curve under the circles, from marker to marker. It leaves and enters a marker on
// the circle away from that circle, so the arrowhead points at the marker and stays clear of the line. `depth` is how far
// down it is pulled.
function passage({ mode, id, added, guarded, new_end: newEnd, on_line: onLine, one_way: oneWay, secret_from: secretFrom, title }, from, to,
  depth, crowded, prefix) {
  // A marker in the middle of its circle has no inner side: a curve leaves it straight down, or, where several end
  // there, towards its other end.
  const attach = ({ area, marker, centre }, other) => {
    const side = Math.sign(centre.x - marker.x) || (crowded.has(area.id) ? Math.sign(marker.x - other.marker.x) : 0);
    const angle = Math.PI / 2 + 0.45 * side;
    return { end: along(marker, angle, PLAN.area + 3), control: along(marker, angle, depth) };
  };
  const [start, end] = [attach(from, to), attach(to, from)];
  // An ordinary way with a lock on it (complexity schematics only) has the lock carry its id and label. A way back that
  // was there before keeps its look, and only the arrowhead of the new direction is tinted.
  const kind = onLine ? 'way' : `passage ${newEnd ? 'returns' : mode}${added ? ' added' : ''}`;
  const group = svgElement('g', { class: `plan-${kind}`, ...(id && !onLine ? { 'data-id': id } : {}) });
  const tint = added ? '-added' : '';
  const [startHead, endHead] = onLine ? ['way', 'way']
    : newEnd ? ['returns', `${mode}-new`] : [`${mode}${tint}`, `${mode}${tint}`];
  const points = [start.end, start.control, end.control, end.end].map(({ x, y }) => `${x.toFixed(1)},${y.toFixed(1)}`);
  const plain = mode === 'way';
  const path = svgElement('path', {
    d: `M${points[0]} C${points[1]} ${points[2]} ${points[3]}`,
    ...(plain ? {} : { 'marker-end': `url(#${prefix}-${endHead})` }),
    ...(plain || mode === 'returns' || oneWay ? {} : { 'marker-start': `url(#${prefix}-${startHead})` }),
  });
  const name = newEnd ? `one-way back, way in ${SECRET_FROM[secretFrom]}`
    : mode === 'secret' ? `passage ${SECRET_FROM[secretFrom]}` : `${guarded ? 'guarded ' : ''}${oneWay ? 'one-way ' : ''}${title || PASSAGE_NAMES[mode]}`;
  group.append(path, ...(onLine ? [] : [svgElement('text', { 'text-anchor': 'middle', class: 'minor' }, name)]));
  return group;
}

// Put each passage's text next to its curve, where it crosses no passage and no other text. It has to be drawn already,
// as that is when a text has a size.
function placePassageTexts(content) {
  const paths = [...content.querySelectorAll('.plan-passage path')];
  const points = (path) => Array.from({ length: 101 }, (_, i) => path.getPointAtLength((path.getTotalLength() * i) / 100));
  const lines = paths.map(points);
  const placed = [...content.querySelectorAll('text, .plan-lock')].filter((text) => !text.closest('.plan-passage'));
  const overlaps = (a, b) => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
  paths.forEach((path, index) => {
    const text = path.nextSibling;
    // below or above the curve from its lowest points up, then beside it
    const low = [...lines[index]].sort((a, b) => b.y - a.y);
    const beside = text.getBBox().width / 2 + 8;
    const spots = [...low.flatMap(({ x, y }) => [{ x, y: y + 20 }, { x, y: y - 10 }]),
      ...low.flatMap(({ x, y }) => [{ x: x + beside, y: y + 5 }, { x: x - beside, y: y + 5 }])];
    spots.some(({ x, y }) => {
      text.setAttribute('x', x);
      text.setAttribute('y', y);
      const box = text.getBBox();
      return !lines.some((line) => line.some((point) => point.x > box.x - 2 && point.x < box.x + box.width + 2
        && point.y > box.y - 2 && point.y < box.y + box.height + 2))
        && !placed.some((other) => overlaps(box, other.getBBox()));
    });
    placed.push(text);
  });
}

/**
 * Draw `graph` into the <svg> element. lockLabels(node) and keyLabels(node) give the text lines next to the markers.
 * `prefix` keeps the ids of the arrowheads apart when the page has several plans.
 */
function drawCirclePlan(svg, graph, { lockLabels, keyLabels, sideLockName, prefix = 'plan' }) {
  let locks;
  let circles;
  if (graph.nodes.filter((node) => node.type === 'lock' && !node.bypass).length > 1) {
    ({ locks, circles } = chainLayout(graph));
  } else {
    const layout = planLayout(graph);
    locks = [{ node: layout.lock, x: 0 }];
    circles = [layout.front, ...layout.behind];
  }
  const named = graph.nodes.filter((node) => node.type === 'lock').length > 1;
  const defs = svgElement('defs');
  for (const mode of [...Object.keys(PASSAGE_NAMES).filter((name) => name !== 'way').flatMap((name) => [name, `${name}-added`]), 'way', `secret-new`]) {
    const marker = svgElement('marker', {
      id: `${prefix}-${mode}`, viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: mode.endsWith('-new') ? 8 : 5, markerHeight: mode.endsWith('-new') ? 8 : 5, orient: 'auto-start-reverse',
      class: mode.replace('-new', '').replace('-', ' '),
    });
    marker.append(svgElement('path', { d: 'M0,0L10,5L0,10z' }));
    defs.append(marker);
  }
  const content = svgElement('g');
  for (const { area, centre, radius } of circles) {
    content.append(svgElement('circle', { class: `plan-circle ${area.outcome || ''}${area.added ? ' added' : ''}`, cx: centre.x, cy: centre.y, r: radius }));
  }
  const byArea = Object.fromEntries(circles.map((circle) => [circle.area.id, circle]));
  // a secret passage is stored in both directions; draw it once
  const span = (edge) => Math.abs(byArea[edge.source].marker.x - byArea[edge.target].marker.x);
  const into = (lock, from) => graph.edges.find((edge) => edge.mode === 'access' && (from ? edge.source : edge.target) === lock);
  const bypasses = graph.nodes.filter((node) => node.bypass)
    .map(({ id, added, guarded, on_line, one_way, label }) => ({ mode: 'bypass', id, added, guarded, on_line, one_way, label, title: sideLockName?.(id), source: into(id, false).source, target: into(id, true).target }));
  // a way back with a passage in beside it is one line: the way out, with a second, secret arrowhead at the end it leads in
  const opposite = (edge, mode) => graph.edges.find((other) => other.mode === mode && other.source === edge.target && other.target === edge.source);
  const lone = graph.edges.find((edge) => edge.mode === 'secret' && !opposite(edge, 'secret') && !opposite(edge, 'returns'));
  if (lone) throw new Error(`No way to draw the one-way secret passage ${lone.source} to ${lone.target}`);
  const passages = [...graph.edges.filter((edge) => edge.mode === 'way' || (edge.mode === 'returns' && !opposite(edge, 'secret'))
    || (edge.mode === 'secret' && (opposite(edge, 'returns') || (edge.source < edge.target && opposite(edge, 'secret')))))
    .map((edge) => (edge.mode === 'secret' && opposite(edge, 'returns') ? { ...edge, new_end: true } : edge)),
    ...bypasses].sort((a, b) => span(a) - span(b));
  const ends = passages.flatMap((edge) => [edge.source, edge.target]);
  const crowded = new Set(ends.filter((id, index) => ends.indexOf(id) !== index));
  // the longer one runs below the shorter one
  passages.forEach((edge, index) => content.append(passage(edge, byArea[edge.source], byArea[edge.target], 290 + 90 * index,
    crowded, prefix)));
  for (const circle of circles) {
    const hasPassage = passages.some((edge) => [edge.source, edge.target].includes(circle.area.id));
    content.append(areaMarker(circle, hasPassage), ...circle.keys.map((key) => keyMarker(key, keyLabels(key.node))));
  }
  for (const { node, x } of locks) {
    const lock = lockMarker(node.id, x, node.added, node.guarded, 0, named);
    const lines = lockLabels(node);
    // inside the circle in front, beside the lock
    if (node.new_guard) lock.classList.add('new-guard');
    lock.append(textLines(lines, -PLAN.lock - (node.guarded ? 14 : 10), 5 - ((lines.length - 1) * PLAN.lineHeight) / 2, 'end'));
    content.append(lock);
  }

  svg.replaceChildren(defs, content);
  // a lock on a way sits halfway along its curve, which has a length only once it is drawn
  const ways = [...content.querySelectorAll('.plan-way path')];
  passages.filter((edge) => edge.on_line).forEach(({ id, added, guarded, label }, index) => {
    const { x, y } = ways[index].getPointAtLength(ways[index].getTotalLength() / 2);
    const marker = lockMarker(id, x, added, guarded, y, named);
    marker.append(textLines([label], 0, PLAN.lock + 18, 'middle'));
    content.append(marker);
  });
  // a side lock has its diamond on its curve, near the end it stands at, and well away from every other curve: one
  // passing close by reads as running through the lock
  const curves = [...content.querySelectorAll('.plan-passage path')].map((path) => ({ path,
    points: Array.from({ length: 201 }, (_, i) => path.getPointAtLength((path.getTotalLength() * i) / 200)) }));
  const spots = Array.from({ length: 81 }, (_, i) => 0.1 + i / 100).sort((a, b) => Math.abs(a - 0.2) - Math.abs(b - 0.2));
  for (const { id, added, guarded } of passages.filter((edge) => edge.mode === 'bypass' && !edge.on_line)) {
    const path = content.querySelector(`.plan-passage[data-id="${id}"] path`);
    const half = PLAN.lock + (guarded ? 7 : 0);
    const others = [...content.querySelectorAll('.plan-area circle, .plan-key circle, text:not(.plan-passage text)')]
      .map((other) => other.getBBox());
    const free = ({ x, y }) => others.every((box) => x + half < box.x || x - half > box.x + box.width
      || y + half < box.y || y - half > box.y + box.height);
    const room = ({ x, y }) => Math.min(...curves.filter((curve) => curve.path !== path)
      .flatMap((curve) => curve.points.map((point) => Math.abs(point.x - x) + Math.abs(point.y - y))));
    const open = spots.map((spot) => path.getPointAtLength(path.getTotalLength() * spot)).filter(free)
      .map((point) => ({ point, gap: room(point) }));
    // the first spot with room to spare, or else the roomiest
    const { x, y } = (open.find(({ gap }) => gap > 3 * half) || open.sort((a, b) => b.gap - a.gap)[0]).point;
    const diamond = lockMarker(id, x, added, guarded, y, named);
    delete diamond.dataset.id;
    diamond.dataset.on = id;
    content.append(diamond);
  }
  placePassageTexts(content);
  const box = content.getBBox();
  const pad = 10;
  svg.setAttribute('viewBox', `${box.x - pad} ${box.y - pad} ${box.width + 2 * pad} ${box.height + 2 * pad}`);
}

// Stand-in for an archetype without a graph: only the area in front of the lock, and the lock. One group, so that it
// fades as a whole and the lines under the markers don't show through.
function drawEmptyPlan(svg) {
  const radius = PLAN.front;
  const centre = { x: -radius, y: 0 };
  const group = svgElement('g', { class: 'plan-empty' });
  group.append(
    svgElement('circle', { class: 'plan-circle', cx: centre.x, cy: centre.y, r: radius }),
    areaMarker({ area: { id: 'A0' }, centre, marker: { x: -2 * radius, y: 0 } }), lockMarker('L1'),
  );
  svg.replaceChildren(group);
  // centred on the circle, where the notice goes
  svg.setAttribute('viewBox', `${-2 * radius - 40} ${-radius - 30} ${2 * radius + 80} ${2 * radius + 60}`);
}
