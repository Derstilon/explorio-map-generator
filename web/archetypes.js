'use strict';

// Values in matrix order, with the abstract meaning shown in the detail panel.
const DIMENSIONS = {
  gate: {
    name: 'Gate',
    values: {
      AND: 'All inputs have to be active.', OR: 'At least one input has to be active.',
      NAND: 'At least one input has to stay inactive.', NOR: 'No input may be active.',
      XOR: 'Exactly one input has to be active.', XNOR: 'All inputs have to agree: none active, or all of them.',
    },
  },
  key_usage: {
    name: 'Keys',
    values: {
      REUSABLE: 'Reusable: an input can be used again after it has acted on the lock.',
      CONSUMABLE: 'Consumable: an input is spent when it acts on the lock.',
    },
  },
  open_mode: {
    name: 'Mode',
    values: {
      PERMANENT: 'Permanent: once the lock changes, it stays that way.',
      TEMPORARY: 'Temporary: the change lasts for a while or can be undone.',
    },
  },
  access: {
    name: 'Access',
    values: {
      REQUIRED_OR_OPTIONAL: 'Required or optional: the player can’t fail it; at most a shortcut is lost.',
      FAILABLE: 'Failable: failing costs a reward, access, spent consumables or a detour through a fail area.',
    },
  },
  base_state: {
    name: 'Starts',
    values: {
      CLOSED: 'Closed: the player works to open the way.', OPEN: 'Open: the way is passable and the player can lose it.',
    },
  },
};
const STATUSES = { named: 'Confirmed name.', proposed: 'Proposed, waiting for the owner.', unusable: 'Can’t be used.' };
// The areas behind the lock (areas_behind in archetype_view.py). In the order of the list's
// groups.
const SHAPES = {
  'two-areas': ['Two areas', 'The lock leads to one of two areas.'],
  'one-area': ['One area', 'The lock leads to one area.'],
  none: ['No graph yet', 'No production creates these.'],
};
// Every choosable facet: the dimensions, the status and the shape.
const FACETS = {
  ...DIMENSIONS, status: { name: 'Status', values: STATUSES },
  shape: { name: 'Graph shape', values: Object.fromEntries(Object.entries(SHAPES).map(([shape, [, meaning]]) => [shape, meaning])) },
};
const COLUMN_FACETS = Object.keys(FACETS).filter((facet) => facet !== 'shape');
const VALUE_LABELS = {
  REUSABLE: 'Reusable', CONSUMABLE: 'Consumable', PERMANENT: 'Permanent', TEMPORARY: 'Temporary',
  REQUIRED_OR_OPTIONAL: 'Req/Opt', FAILABLE: 'Failable', CLOSED: 'Closed', OPEN: 'Open',
  ...Object.fromEntries(Object.entries(SHAPES).map(([shape, [name]]) => [shape, name])),
  // a single graph's tag also names its connections (graph_shape); the groups don't
  'one-area-secret': 'One area, secret passage', 'two-areas-secret': 'Two areas, secret passage',
  'one-area-bypass': 'One area, side lock', 'two-areas-bypass': 'Two areas, side lock',
  'two-areas-bypass-secret': 'Two areas, side lock and secret passage',
  'two-areas-bypass-returns': 'Two areas, side lock and one-way back',
  'two-areas-returns-secret': 'Two areas, one-way back and secret passage',
  'one-area-returns': 'One area, one-way back', 'two-areas-returns': 'Two areas, one-way back',
};
// What a meta production does to a graph, for the caption.
const META_EFFECTS = {
  P8: 'adds a key', P9: 'adds a secret passage',
  P11: 'adds a key that disarms the trap to the fail area',
  P13: 'shows its key as already used, so the lock stands open',
  P14: 'adds a guarded side lock past two locks',
  P15: 'adds a side lock as a shortcut, with its key behind the lock',
  P16: 'adds a side lock from a deep area back to a hub',
};
const GROUPS = {
  enclose: 'Enclosing: a new lock goes in front of something',
  extend: 'Extending: something is added to an existing lock, key or way',
};
const ADDITIONS = { bypass: 'side lock', clue: 'clue', secret: 'secret passage' };
const GATE_CASES = [
  ['none active', { NAND: 1, NOR: 1, XNOR: 1 }], ['exactly one', { OR: 1, NAND: 1, XOR: 1 }],
  ['several, not all', { OR: 1, NAND: 1 }], ['all active', { AND: 1, OR: 1, XNOR: 1 }],
];

const facetValue = (archetype, facet) => (facet in DIMENSIONS ? archetype.combination[facet] : archetype[facet] || 'none');
const valueLabel = (value) => VALUE_LABELS[value] || value;
const isUsed = (archetype) => archetype.created_by.length > 0;
const productionNumbers = (archetype) => [...new Set(archetype.created_by.map((source) => `P${source.number}`))];

// Sort keys by column; ties keep the matrix order.
const byText = (get) => (a, b) => get(a).localeCompare(get(b), 'en', { numeric: true });
const byFacet = (facet) => {
  const order = Object.keys(FACETS[facet].values);
  return (a, b) => order.indexOf(facetValue(a, facet)) - order.indexOf(facetValue(b, facet));
};
const COLUMNS = {
  name: { name: 'Name', compare: byText((archetype) => archetype.name) },
  ...Object.fromEntries(COLUMN_FACETS.map((facet) => [facet, { name: FACETS[facet].name, compare: byFacet(facet) }])),
  // used archetypes first, by production number
  production: {
    name: 'Created by',
    compare: (a, b) => isUsed(b) - isUsed(a) || byText((archetype) => productionNumbers(archetype).join())(a, b),
  },
};

const view = {
  archetypes: [], visible: [], filters: {}, query: '', hideUnused: false, grouped: true, sort: 'matrix', descending: false,
  selected: null, graph: 0, // the shown graph of the selected archetype
  tab: 'archetypes', complexities: [], complexity: null, // the complexity a link led to
};

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// ---------- URL ----------

function readHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  for (const [facet, { values }] of Object.entries(FACETS)) {
    view.filters[facet] = new Set((params.get(facet) || '').split(',').filter((value) => value in values));
  }
  view.query = params.get('q') || '';
  view.hideUnused = params.get('unused') === '0';
  view.grouped = params.get('group') !== '0';
  view.sort = params.get('sort') in COLUMNS ? params.get('sort') : 'matrix';
  view.descending = view.sort !== 'matrix' && params.get('dir') === 'desc';
  view.selected = params.get('id');
  view.tab = params.get('tab') === 'complexities' ? 'complexities' : 'archetypes';
  view.complexity = params.get('complexity');
  const graphs = view.archetypes.find(({ id }) => id === view.selected)?.graphs || [];
  view.graph = Math.max(0, graphs.findIndex((_, index) => String(index + 1) === params.get('graph')));
}

function writeHash() {
  const params = new URLSearchParams();
  if (view.query) params.set('q', view.query);
  for (const [facet, chosen] of Object.entries(view.filters)) if (chosen.size) params.set(facet, [...chosen].join(','));
  if (view.hideUnused) params.set('unused', '0');
  if (!view.grouped) params.set('group', '0');
  if (view.sort !== 'matrix') params.set('sort', view.sort);
  if (view.descending) params.set('dir', 'desc');
  if (view.selected) params.set('id', view.selected);
  if (view.tab !== 'archetypes') params.set('tab', view.tab);
  if (view.tab === 'complexities' && view.complexity) params.set('complexity', view.complexity);
  if (view.graph) params.set('graph', view.graph + 1);
  history.replaceState(null, '', `#${params}`);
}

// ---------- list ----------

function matchesQuery(archetype) {
  const text = [archetype.name, archetype.id, archetype.play_pattern, archetype.unusable_reason, ...archetype.examples,
    archetype.details, archetype.mechanics, ...archetype.gate_cases, ...archetype.differs_from.map(({ text }) => text),
    ...archetype.notes].join('\n').toLowerCase();
  return view.query.toLowerCase().split(/\s+/).every((word) => text.includes(word));
}

// A facet with nothing chosen allows every value; `except` leaves one facet out, for its own counts.
function passes(archetype, except) {
  return (!view.hideUnused || isUsed(archetype)) && matchesQuery(archetype)
    && Object.entries(view.filters).every(([facet, chosen]) => facet === except || !chosen.size
      || chosen.has(facetValue(archetype, facet)));
}

function sorted(archetypes) {
  const result = [...archetypes];
  const sign = view.descending ? -1 : 1;
  if (view.sort === 'matrix') return result;
  return result.sort((a, b) => sign * COLUMNS[view.sort].compare(a, b));
}

function render() {
  view.visible = sorted(view.archetypes.filter((archetype) => passes(archetype)));
  // the sort is stable, so each group keeps the chosen order
  if (view.grouped) view.visible.sort(byFacet('shape'));
  if (!view.visible.some((archetype) => archetype.id === view.selected)) {
    Object.assign(view, { selected: view.visible.length ? view.visible[0].id : null, graph: 0 });
  }
  renderControls();
  renderRows();
  renderDetail();
  showTab();
  writeHash();
}

function renderControls() {
  if ($('search').value.trim() !== view.query) $('search').value = view.query;
  $('hide-unused').checked = view.hideUnused;
  $('group').checked = view.grouped;
  document.querySelectorAll('#filters button').forEach((button) => {
    const { facet, value } = button.dataset;
    button.setAttribute('aria-pressed', view.filters[facet].has(value));
    button.querySelector('small').textContent = view.archetypes
      .filter((archetype) => passes(archetype, facet) && facetValue(archetype, facet) === value).length;
  });
  document.querySelectorAll('#columns th').forEach((th) => {
    const active = th.dataset.column === view.sort;
    th.setAttribute('aria-sort', !active ? 'none' : view.descending ? 'descending' : 'ascending');
  });
}

function countText() {
  if (view.tab === 'complexities') {
    const proposed = view.complexities.filter(({ status }) => status === 'proposed').length;
    return `${view.complexities.length} complexities · ${view.complexities.length - proposed} implemented · ${proposed} proposed`;
  }
  const unused = view.visible.filter((archetype) => !isUsed(archetype)).length;
  return `${view.visible.length} of ${view.archetypes.length} archetypes`
    + ` · ${view.visible.length - unused} created by the generator · ${unused} unused`;
}

// ---------- complexities ----------

// The filters and the list belong to the archetypes.
function showTab() {
  const complexities = view.tab === 'complexities';
  $('browser').hidden = complexities;
  $('complexities').hidden = !complexities;
  document.querySelectorAll('#sidebar section').forEach((section) => { section.hidden = complexities; });
  document.querySelectorAll('#tabs button').forEach((button) => {
    button.setAttribute('aria-pressed', button.dataset.tab === view.tab);
  });
  $('count').textContent = countText();
  if (complexities) renderComplexity();
}

function openArchetype(id) {
  view.tab = 'archetypes';
  select(id);
  showTab();
}

function openComplexity(id) {
  Object.assign(view, { tab: 'complexities', complexity: id });
  showTab();
  writeHash();
}

function linkButton(name, open) {
  const button = Object.assign(element('button', name), { type: 'button' });
  button.addEventListener('click', open);
  return button;
}

// A term and its comma-separated links; targets that are not archetypes have no id and stay plain text.
function linkRow(term, links, open) {
  const list = element('dd');
  links.forEach(({ id, name }, index) => {
    if (index) list.append(', ');
    list.append(id ? linkButton(name, () => open(id)) : name);
  });
  if (!links.length) list.append('nothing');
  return [element('dt', term), list];
}

function complexityRow(complexity) {
  const { id, name, status, productions } = complexity;
  const row = element('tr');
  row.dataset.id = id;
  row.append(element('td', name), element('td', status), element('td', productions.join(', ') || 'none'));
  row.addEventListener('click', () => openComplexity(id));
  return row;
}

function renderComplexity() {
  const complexity = view.complexities.find(({ id }) => id === view.complexity) || view.complexities[0];
  view.complexity = complexity.id;
  const { name, group, status, play_pattern: pattern, productions, notes, graphs } = complexity;
  document.querySelectorAll('#complexity-rows tr[data-id]').forEach((row) => {
    const selected = row.dataset.id === complexity.id;
    row.setAttribute('aria-selected', selected);
    row.tabIndex = selected ? 0 : -1;
    if (selected) row.scrollIntoView({ block: 'nearest' });
  });
  $('complexity-name').textContent = name;
  $('complexity-tags').replaceChildren(element('span', status, `tag ${status}`),
    element('span', productions.length ? `done by ${productions.join(', ')}` : 'no production yet', 'tag'));
  $('complexity-pattern').textContent = pattern;
  $('complexity-only-for').textContent = complexity.only_for ? `Only for: ${complexity.only_for}.` : '';
  const links = [];
  if (status === 'proposed') {
    if (complexity.candidates.length) links.push(...linkRow('Could be served by', complexity.candidates, openArchetype));
  } else {
    if (group === 'enclose') links.push(...linkRow('Applied by', complexity.applied_by, openArchetype));
    links.push(...linkRow(group === 'enclose' ? 'Can enclose' : 'Can extend', complexity.targets, openArchetype));
    if (complexity.candidates.length) links.push(...linkRow('Could also be served by', complexity.candidates, openArchetype));
  }
  $('complexity-links').replaceChildren(...links);
  $('complexity-notes').replaceChildren(...notes.map((note) => element('li', note)));
  // a complexity with variants has a drawing for each, one above the other
  ['complexity', 'complexity-2'].forEach((prefix, index) => {
    const svg = $(prefix === 'complexity' ? 'complexity-plan' : 'complexity-plan-2');
    svg.toggleAttribute('hidden', !graphs[index]);
    if (!graphs[index]) return svg.replaceChildren();
    drawCirclePlan(svg, graphs[index], {
      lockLabels: (node) => [node.label],
      sideLockName: (id) => `side lock ${id}`,
      keyLabels: (node) => [node.opens ? `${node.label} → ${node.opens.join(', ')}` : node.label],
      prefix,
    });
    svg.setAttribute('aria-label', `Schematic of ${name}${graphs.length > 1 ? `, variant ${index + 1}` : ''}`);
  });
}

function moveComplexity(event) {
  const rows = [...document.querySelectorAll('#complexity-rows tr[data-id]')];
  const index = rows.findIndex((row) => row.dataset.id === view.complexity);
  const target = { ArrowUp: index - 1, ArrowDown: index + 1, Home: 0, End: rows.length - 1 }[event.key];
  if (target === undefined) return;
  event.preventDefault();
  const row = rows[Math.max(0, Math.min(target, rows.length - 1))];
  openComplexity(row.dataset.id);
  row.focus();
}

function buildComplexities() {
  $('complexity-rows').append(...Object.entries(GROUPS).flatMap(([group, title]) => {
    const header = element('tr', undefined, 'group');
    header.append(Object.assign(element('th', title), { colSpan: 3, scope: 'rowgroup' }));
    return [header, ...view.complexities.filter((complexity) => complexity.group === group).map(complexityRow)];
  }));
  $('complexity-rows').addEventListener('keydown', moveComplexity);
  $('complexity-legend').replaceChildren(
    legendItem('access', COLORS.added.border, 'tinted: what the complexity adds', COLORS.added.fill),
    legendItem('lock', COLORS.lock.border, 'lock; with more than one, its id is inside and keys point to it (key → L2)', COLORS.lock.fill),
    legendItem('key', COLORS.key.border, 'key, in the area it lies in', COLORS.key.fill),
    legendItem('key clue', COLORS.added.fill, 'a key that became a clue', COLORS.key.fill),
    legendItem('key guarded', COLORS.guard, 'guarded: dangerous to get to, never moved deeper; orange where the guard is added', COLORS.key.fill),
  );
  document.querySelectorAll('#tabs button').forEach((button) => button.addEventListener('click', () => {
    view.tab = button.dataset.tab;
    showTab();
    writeHash();
  }));
}

function groupHeader(shape) {
  const [name, meaning] = SHAPES[shape];
  const row = element('tr', undefined, 'group');
  const cell = element('th', `${name} `);
  Object.assign(cell, { colSpan: Object.keys(COLUMNS).length, scope: 'rowgroup' });
  cell.append(element('small', `${view.visible.filter((archetype) => facetValue(archetype, 'shape') === shape).length} · ${meaning}`));
  row.append(cell);
  return row;
}

function renderRows() {
  $('rows').replaceChildren(...view.visible.flatMap((archetype, index) => {
    const row = element('tr', undefined, isUsed(archetype) ? '' : 'unused');
    row.dataset.id = archetype.id;
    row.append(element('td', archetype.name));
    for (const facet of COLUMN_FACETS) row.append(element('td', valueLabel(facetValue(archetype, facet))));
    row.append(element('td', isUsed(archetype) ? productionNumbers(archetype).join(', ') : 'unused'));
    row.addEventListener('click', () => select(archetype.id));
    const shape = facetValue(archetype, 'shape');
    const startsGroup = view.grouped && (!index || shape !== facetValue(view.visible[index - 1], 'shape'));
    return startsGroup ? [groupHeader(shape), row] : [row];
  }));
  $('empty').hidden = view.visible.length > 0;
  markSelected();
}

function markSelected() {
  const rows = [...document.querySelectorAll('#rows tr[data-id]')];
  // a neighbour link can select a filtered-out archetype: the list still has to be reachable with Tab
  const tabbable = rows.find((row) => row.dataset.id === view.selected) || rows[0];
  rows.forEach((row) => {
    row.setAttribute('aria-selected', row.dataset.id === view.selected);
    row.tabIndex = row === tabbable ? 0 : -1;
  });
}

function select(id) {
  Object.assign(view, { selected: id, graph: 0 });
  markSelected();
  renderDetail();
  writeHash();
}

function moveSelection(event) {
  const index = view.visible.findIndex((archetype) => archetype.id === view.selected);
  const last = view.visible.length - 1;
  const target = { ArrowUp: index - 1, ArrowDown: index + 1, Home: 0, End: last }[event.key];
  if (target === undefined || last < 0) return;
  event.preventDefault();
  select(view.visible[Math.max(0, Math.min(target, last))].id);
  document.querySelector('#rows tr[aria-selected="true"]').focus();
}

// ---------- detail ----------

// the state is the graph's own: a lock with a spent key stands open under an archetype that starts closed
function lockLabels(archetype, { lock_state: state }) {
  const { gate, open_mode: mode, access } = archetype.combination;
  return [`LOCK ${gate}`, `starts ${valueLabel(state).toLowerCase()}`, valueLabel(mode).toLowerCase(), valueLabel(access).toLowerCase()];
}

function keyLabels(node) {
  // a key that disarms the trap is not one of the lock's inputs, so its usage means nothing
  if (node.disarms) return [node.id, 'disarms'];
  // a clue doesn't act on the lock, so its usage means nothing
  if (node.key_type === 'CLUE') return [node.id, node.intent ? `${node.intent} clue` : 'clue'];
  const kind = [valueLabel(node.reusability), ...(node.key_type === 'PRIMARY' ? [] : [node.key_type]), ...(node.trap ? ['trap'] : [])];
  // a guarded key is told by its dashed ring: the word would not fit beside a key on the fail circle
  return [node.id, kind.join(', ').toLowerCase()];
}

function renderPlan(archetype) {
  const { graphs } = archetype;
  $('plan-panel').classList.toggle('empty', !graphs.length);
  $('carousel').hidden = graphs.length < 2;
  $('detail-shape').textContent = valueLabel(graphs.length ? graphs[view.graph].shape : 'none');
  if (!graphs.length) {
    drawEmptyPlan($('plan'));
    $('plan').setAttribute('aria-label', `No graph yet for ${archetype.name}`);
    return;
  }
  const { productions, then, left_out: leftOut, graph } = graphs[view.graph];
  // beside a side lock, each key names the lock it is for, and a side lock with a choice of keys says so
  const sideLock = graph.nodes.find((node) => node.bypass);
  drawCirclePlan($('plan'), graph, {
    lockLabels: (node) => lockLabels(archetype, node),
    keyLabels: (node) => {
      const [first, ...rest] = keyLabels(node);
      return [sideLock ? `${first} → ${node.lock}` : first, ...rest];
    },
    sideLockName: (id) => `side lock ${id}${sideLock.keys.length > 1 ? ', either key' : ''}`,
  });
  $('plan').setAttribute('aria-label', `Circle plan of ${archetype.name}`);
  $('graph-position').textContent = `Graph ${view.graph + 1} of ${graphs.length}`;
  const failArea = graph.nodes.find((node) => node.outcome === 'fail');
  const passage = then === 'P9' && failArea ? graph.edges.filter((edge) => edge.mode === 'secret' && [edge.source, edge.target].includes(failArea.id)) : [];
  // where a one-way way back leads out already, the passage only leads in
  const wayIn = passage.length === 1;
  $('graph-caption').textContent = leftOut.length
    ? `The core of what ${productions.join(' or ')} builds from area A0, without the ${leftOut.map((addition) => ADDITIONS[addition]).join(' and ')}.`
      + (leftOut.includes('bypass') ? ' The side lock is there because the goal lies behind the lock: who fails takes the long way.' : '')
    : `Built by ${productions.join(' or ')}, starting from area A0${then ? `; then ${then} ${wayIn ? 'adds a secret way in beside the one-way back (rare)' : `${META_EFFECTS[then]}${passage.length ? ' to the fail area (rare)' : ''}`}` : ''}.`;
  const keys = graph.nodes.filter((node) => node.type === 'key');
  $('graph-legend').replaceChildren(
    legendItem('key', COLORS.access.border, 'circle: an area', COLORS.access.fill),
    legendItem('lock', COLORS.lock.border, 'lock, where two areas touch', COLORS.lock.fill),
    legendItem('key', COLORS.key.border, 'key (input), in the area it lies in', COLORS.key.fill),
    ...(keys.some((node) => node.trap) ? [legendItem('key trap', COLORS.trap, 'trap: using it triggers the fail state', COLORS.key.fill)] : []),
    ...(keys.some((node) => node.guarded) ? [legendItem('key guarded', COLORS.guard, 'guarded: getting it is dangerous', COLORS.key.fill)] : []),
    ...(keys.some((node) => node.key_type === 'CLUE') ? [legendItem('key clue', COLORS.key.border, 'clue: a hint, doesn’t act on the lock')] : []),
  );
}

// Past the last graph comes the first one again.
function turnGraph(step) {
  const archetype = view.archetypes.find(({ id }) => id === view.selected);
  view.graph = (view.graph + step + archetype.graphs.length) % archetype.graphs.length;
  renderPlan(archetype);
  writeHash();
}

function createdByText(archetype) {
  if (!isUsed(archetype)) return 'unused';
  return `created by ${productionNumbers(archetype).join(', ')}`;
}

function renderDetail() {
  const archetype = view.archetypes.find(({ id }) => id === view.selected);
  $('detail').hidden = !archetype;
  if (!archetype) return;
  $('detail-name').textContent = archetype.name;
  $('detail-tags').replaceChildren(
    element('span', archetype.status, `tag ${archetype.status}`), element('span', createdByText(archetype), 'tag'),
    Object.assign(element('span', '', 'tag'), { id: 'detail-shape' }),
  );
  $('detail-pattern').textContent = archetype.play_pattern || `Not usable: ${archetype.unusable_reason}`;
  $('detail-details').textContent = archetype.details;
  $('detail-complexities').replaceChildren(...linkRow('Applied as', archetype.applied_as, openComplexity),
    ...linkRow('Can receive', archetype.can_receive, openComplexity));
  $('detail-mechanics').textContent = archetype.mechanics;
  $('detail-combination').replaceChildren(...Object.entries(DIMENSIONS).flatMap(([dimension, { name, values }]) => {
    const value = archetype.combination[dimension];
    return [element('dt', dimension === 'gate' ? value : name), element('dd', values[value])];
  }));
  $('detail-gate').replaceChildren(...GATE_CASES.map(([name, gates]) => {
    const holds = archetype.combination.gate in gates;
    const box = element('div', undefined, holds ? 'holds' : '');
    box.append(element('strong', holds ? '✓' : '✗'), element('span', name));
    return box;
  }));
  $('detail-cases').replaceChildren(...archetype.gate_cases.map((text, index) => element('li', `${GATE_CASES[index][0]}: ${text}`)));
  $('detail-differs').hidden = !archetype.differs_from.length;
  $('detail-differs').querySelector('ul').replaceChildren(...archetype.differs_from.map(({ id, name, text }) => {
    const link = Object.assign(element('button', name), { type: 'button' });
    link.addEventListener('click', () => select(id));
    const item = element('li');
    item.append(link, `: ${text}`);
    return item;
  }));
  $('detail-notes').hidden = !archetype.notes.length;
  $('detail-notes').querySelector('ul').replaceChildren(...archetype.notes.map((note) => element('li', note)));
  $('detail-examples').replaceChildren(...(archetype.examples.length ? archetype.examples : ['No examples yet.'])
    .map((example) => element('li', example)));
  renderPlan(archetype);
  $('detail').scrollTop = 0;
}

// ---------- wiring ----------

// Clicking a header again reverses the order, a third click goes back to the matrix order.
function sortBy(column) {
  if (view.sort !== column) Object.assign(view, { sort: column, descending: false });
  else if (!view.descending) view.descending = true;
  else Object.assign(view, { sort: 'matrix', descending: false });
  render();
}

function buildControls() {
  $('filters').replaceChildren(...Object.entries(FACETS).map(([facet, { name, values }]) => {
    const group = element('div', undefined, 'facet');
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', name);
    group.append(element('span', name), ...Object.entries(values).map(([value, meaning]) => {
      const button = element('button', `${valueLabel(value)} `);
      Object.assign(button, { type: 'button', title: meaning });
      Object.assign(button.dataset, { facet, value });
      button.append(element('small'));
      button.addEventListener('click', () => {
        const chosen = view.filters[facet];
        if (!chosen.delete(value)) chosen.add(value);
        render();
      });
      return button;
    }));
    return group;
  }));
  $('columns').replaceChildren(...Object.entries(COLUMNS).map(([column, { name }]) => {
    const th = element('th');
    th.dataset.column = column;
    const button = element('button', name);
    button.type = 'button';
    button.title = 'Sort; click again to reverse, a third time for the matrix order';
    button.addEventListener('click', () => sortBy(column));
    th.append(button);
    return th;
  }));
  $('search').addEventListener('input', (event) => { view.query = event.target.value.trim(); render(); });
  $('hide-unused').addEventListener('change', (event) => { view.hideUnused = event.target.checked; render(); });
  $('group').addEventListener('change', (event) => { view.grouped = event.target.checked; render(); });
  $('reset').addEventListener('click', () => {
    Object.values(view.filters).forEach((chosen) => chosen.clear());
    Object.assign(view, { query: '', hideUnused: false });
    render();
  });
  $('rows').addEventListener('keydown', moveSelection);
  $('graph-previous').addEventListener('click', () => turnGraph(-1));
  $('graph-next').addEventListener('click', () => turnGraph(1));
}

async function start() {
  linkViews('archetypes');
  try {
    [view.archetypes, view.complexities] = await Promise.all(['api/archetypes', 'api/complexities'].map(async (url) => {
      const response = await fetch(url);
      if (!response.ok) throw new Error(response.statusText);
      return response.json();
    }));
  } catch (error) {
    $('error').textContent = `Loading the archetypes failed: ${error.message}`;
    $('error').hidden = false;
    // nothing to list, filter or show
    document.querySelectorAll('#sidebar section, #browser, #tabs').forEach((part) => { part.hidden = true; });
    return;
  }
  buildControls();
  buildComplexities();
  readHash();
  render();
  // render() updates the hash with replaceState, which fires no hashchange; this reacts to edits and back/forward
  window.addEventListener('hashchange', () => { readHash(); render(); });
}

start();
