#!/usr/bin/env node
// Headless browser check of the generator GUI (gui.py).
//
// Usage: start `python gui.py --no-browser --port 8765`, then
//   node tools/gui-browser-check.cjs [base-url] [screenshot-path]
// Defaults: http://127.0.0.1:8765/ and ./gui-check.png.
// Playwright is loaded with require('playwright'), or from the path in
// PLAYWRIGHT_MODULE (a playwright package directory). Every line prints PASS or
// FAIL; the exit code is the number of failures.
'use strict';

const fs = require('fs');
const path = require('path');
const os = require('os');

const playwright = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const baseUrl = process.argv[2] || 'http://127.0.0.1:8765/';
const screenshotPath = process.argv[3] || 'gui-check.png';

let failures = 0;
function check(name, condition, detail = '') {
  console.log(`${condition ? 'PASS' : 'FAIL'} ${name}${detail ? ` (${detail})` : ''}`);
  if (!condition) failures += 1;
}

async function waitForFrames(page, count) {
  await page.waitForFunction((n) => document.querySelectorAll('#frames li').length === n, count, { timeout: 15000 });
}

async function download(page, buttonId) {
  const [file] = await Promise.all([page.waitForEvent('download'), page.click(`#${buttonId}`)]);
  const target = path.join(os.tmpdir(), `explorio-gui-check-${Date.now()}-${file.suggestedFilename()}`);
  await file.saveAs(target);
  const content = fs.readFileSync(target);
  fs.unlinkSync(target);
  return { name: file.suggestedFilename(), content };
}

(async () => {
  const browser = await playwright.chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, acceptDownloads: true });
  const consoleProblems = [];
  page.on('console', (message) => {
    if (['error', 'warning'].includes(message.type())) consoleProblems.push(message.text());
  });
  page.on('pageerror', (error) => consoleProblems.push(error.message));

  // 1. Load with parameters in the URL hash: only the chest productions P1b and P1c, so every step adds one
  // lock, key and area, and the first step (P1c) moves the goal key.
  const productionNames = (await (await fetch(`${baseUrl}api/productions`)).json()).map((production) => production.name);
  const chestsOnly = productionNames.filter((name) => !['P1b', 'P1c'].includes(name)).map((name) => `w_${name}=0`).join('&');
  await page.goto(`${baseUrl}#seed=42&steps=9&${chestsOnly}`);
  await waitForFrames(page, 12);
  check('loads with seed 42 and 12 frames (seed, 9 steps, 2 biome passes)',
    (await page.textContent('#status-seed')) === 'Seed 42');
  check('starts on the last frame', (await page.textContent('#status-frame')).startsWith('Encounter biomes · 12/12'));
  const nodeCount = await page.evaluate(() => cy.nodes().length);
  check('final graph has 30 nodes (3 seed + 3 per production)', nodeCount === 30, `got ${nodeCount}`);

  // 2. Start and goal markers.
  const roles = await page.evaluate(() => ({
    start: cy.nodes('[role="start"]').map((node) => [node.id(), node.style('shape'), node.data('label')]),
    goal: cy.nodes('[role="goal"]').map((node) => [node.id(), node.style('shape'), node.data('label')]),
  }));
  check('the entrance lock is marked START as a star', JSON.stringify(roles.start) === JSON.stringify([['L0', 'star', 'START · L0']]),
    JSON.stringify(roles.start));
  check('the dungeon key is marked GOAL as an octagon', JSON.stringify(roles.goal) === JSON.stringify([['K0', 'round-octagon', 'GOAL · K0']]),
    JSON.stringify(roles.goal));

  // 3. Stepping and highlights.
  await page.click('#first');
  check('reset shows the seed graph', (await page.textContent('#status-frame')).startsWith('Seed graph · 1/12'));
  check('seed graph has 3 nodes', (await page.evaluate(() => cy.nodes().length)) === 3);
  await page.click('#forward');
  const step1 = await page.evaluate(() => ({
    title: document.querySelector('#status-frame').textContent,
    nodes: cy.nodes().length,
    added: cy.nodes('.added').map((node) => node.id()).sort(),
    removedEdges: cy.edges('.removed').length,
  }));
  check('step forward applies one production', step1.title.startsWith('Step 1:') && step1.nodes === 6, step1.title);
  check('the step highlights its 3 new nodes', step1.added.length === 3, step1.added.join(','));
  check('the step shows the moved edge as removed', step1.removedEdges === 1);
  const positionBefore = await page.evaluate(() => cy.$id('A0').position());
  await page.keyboard.press('End');
  const positionAfter = await page.evaluate(() => cy.$id('A0').position());
  check('nodes keep their position across steps',
    positionBefore.x === positionAfter.x && positionBefore.y === positionAfter.y);

  // 3. Hover tooltip on a lock.
  const lockPoint = await page.evaluate(() => {
    const box = document.getElementById('graph').getBoundingClientRect();
    const position = cy.$id('L1').renderedPosition();
    return { x: box.left + position.x, y: box.top + position.y };
  });
  await page.mouse.move(lockPoint.x, lockPoint.y);
  await page.waitForSelector('#tooltip:not([hidden])', { timeout: 5000 });
  const tooltip = await page.textContent('#tooltip');
  check('hovering a lock shows its attributes',
    tooltip.includes('L1') && tooltip.includes('Logic gate') && tooltip.includes('AND') && tooltip.includes('Created by'),
    tooltip.slice(0, 80));
  check('the lock tooltip shows its archetype name and play pattern',
    tooltip.includes('ArchetypeLocked Chest') && tooltip.includes('Play patternBring every required key'),
    tooltip.slice(tooltip.indexOf('Archetype'), tooltip.indexOf('Archetype') + 80));
  await page.mouse.move(5, 5);
  check('tooltip hides when the pointer leaves', await page.isHidden('#tooltip'));

  // 4. Exports.
  const json = await download(page, 'export-json');
  const exported = JSON.parse(json.content.toString());
  check('JSON export is the final graph with schema and seed',
    exported.schema === 'explorio.story-graph.v1' && exported.seed === 42 && exported.nodes.length === 30, json.name);
  const png = await download(page, 'export-png');
  check('PNG export is a PNG image', png.content.subarray(1, 4).toString() === 'PNG' && png.content.length > 10000,
    `${png.name}, ${png.content.length} bytes`);
  const svg = await download(page, 'export-svg');
  const svgText = svg.content.toString();
  check('SVG export has the seed caption and all nodes',
    svgText.startsWith('<svg') && svgText.includes('seed 42') && svgText.includes('START · L0')
    && svgText.includes('GOAL · K0') && (svgText.match(/>L\d+</g) || []).length === 9, svg.name);
  const encounterColors = await page.evaluate(() => [...new Set(cy.nodes('[pieCount > 0]')
    .flatMap((node) => [1, 2, 3, 4].slice(0, node.data('pieCount')).map((i) => node.data(`pie${i}`))))]);
  check('SVG export draws every encounter colour the canvas shows',
    encounterColors.length > 0 && encounterColors.every((color) => svgText.includes(`fill="${color}"`)),
    encounterColors.join(','));

  // 5. Controls: disable P1c, so P1b has nothing to match on the seed graph.
  await page.uncheck('#use-P1c');
  await page.click('#generate');
  await waitForFrames(page, 3);
  check('with only P1b enabled generation stops early and says why',
    (await page.textContent('#status-frame')).includes('no enabled production matched'));
  check('URL hash records the parameters', (await page.evaluate(() => location.hash)).includes('w_P1c=0'));
  await page.check('#use-P1c');
  await page.fill('#seed', '7');
  await page.fill('#steps', '4');
  await page.press('#steps', 'Enter');
  await waitForFrames(page, 7);
  check('Enter in a field regenerates with the new seed', (await page.textContent('#status-seed')) === 'Seed 7');
  await page.fill('#seed', '9');
  await page.focus('#generate');
  await page.keyboard.press('Space');
  await page.waitForFunction(() => document.querySelector('#status-seed').textContent === 'Seed 9', null, { timeout: 15000 })
    .catch(() => {});
  await page.focus('#back');
  const beforeArrow = await page.textContent('#status-frame');
  await page.keyboard.press('ArrowLeft');
  check('arrow keys still step while a timeline button has focus',
    (await page.textContent('#status-frame')) !== beforeArrow);
  check('Space on a focused button presses it instead of playing',
    (await page.textContent('#status-seed')) === 'Seed 9' && (await page.textContent('#play')) !== '⏸');
  await page.goto('about:blank');
  await page.goto(`${baseUrl}#seed=-5&steps=4`);
  await waitForFrames(page, 7);
  check('a negative seed from the URL is kept',
    (await page.textContent('#status-seed')) === 'Seed -5' && (await page.evaluate(() => location.hash)).includes('seed=-5'));
  await page.fill('#seed', '7');
  await page.click('#generate');
  await page.waitForFunction(() => document.querySelector('#status-seed').textContent === 'Seed 7', null, { timeout: 15000 });

  // 6. Same seed, same graph.
  const fingerprint = () => page.evaluate(() => JSON.stringify(cy.nodes().map((node) => [node.id(), node.data('env_biome')])));
  const first = await fingerprint();
  await page.click('#generate');
  await waitForFrames(page, 7);
  check('regenerating the same seed gives the same graph', first === (await fingerprint()));

  // 6b. All productions: varied archetypes and the returns and secret edges, on the canvas and in the SVG.
  await page.goto('about:blank');
  await page.goto(`${baseUrl}#seed=1&steps=30`);
  await waitForFrames(page, 33);
  const mixed = await page.evaluate(() => ({
    archetypes: new Set(cy.nodes('[type="lock"]').map((node) => node.data('archetype')).filter(Boolean)).size,
    returns: cy.edges('[mode="returns"]').map((edge) => edge.style('line-style')),
    secret: cy.edges('[mode="secret"]').map((edge) => edge.style('line-color')),
  }));
  check('all productions give several archetypes', mixed.archetypes >= 4, `${mixed.archetypes} archetypes`);
  check('returns edges are dotted and secret edges purple',
    mixed.returns.length > 0 && mixed.returns.every((style) => style === 'dotted')
    && mixed.secret.length > 0 && mixed.secret.every((color) => color === 'rgb(106,61,154)'),
    JSON.stringify(mixed));
  const mixedSvg = (await download(page, 'export-svg')).content.toString();
  check('SVG export draws returns and secret edges', mixedSvg.includes('url(#arrow-returns)') && mixedSvg.includes('url(#arrow-secret)'));
  const ringCounts = await page.evaluate(() => [cy.nodes('[?trap]').length, cy.nodes('[key_type="CLUE"]').length]);
  check('SVG export draws the rings of trap and clue keys', ringCounts.every((count) => count > 0)
    && ['trap', 'clue'].every((name, index) => mixedSvg.split(`<circle class="${name}"`).length - 1 === ringCounts[index]), ringCounts.join());

  // 7. Many steps on a small window: the page must not grow, the sidebar stays visible,
  //    and the step strip scrolls to the current step without scrolling the page.
  await page.setViewportSize({ width: 1024, height: 700 });
  await page.goto('about:blank');
  await page.goto(`${baseUrl}#seed=42&steps=200`);
  await waitForFrames(page, 203);
  const layout = async () => page.evaluate(() => {
    const strip = document.getElementById('frames');
    const chip = strip.querySelector('li.current').getBoundingClientRect();
    const box = strip.getBoundingClientRect();
    return {
      pageWidth: document.documentElement.scrollWidth, pageHeight: document.documentElement.scrollHeight,
      scrollX: window.scrollX, scrollY: window.scrollY,
      sidebarLeft: document.getElementById('sidebar').getBoundingClientRect().left,
      chipVisible: chip.left >= box.left - 1 && chip.right <= box.right + 1,
      stripScroll: strip.scrollLeft,
    };
  });
  let measured = await layout();
  check('200 steps: the page fits the window and does not scroll',
    measured.pageWidth === 1024 && measured.pageHeight === 700 && measured.scrollX === 0 && measured.scrollY === 0,
    JSON.stringify(measured));
  check('200 steps: the sidebar stays visible', measured.sidebarLeft === 0);
  check('200 steps: the strip shows the current (last) step', measured.chipVisible && measured.stripScroll > 0);
  await page.keyboard.press('Home');
  measured = await layout();
  check('Home scrolls the strip back to the first step without moving the page',
    measured.chipVisible && measured.stripScroll === 0 && measured.scrollX === 0 && measured.scrollY === 0);
  await page.keyboard.press('End');
  const bigPng = await download(page, 'export-png');
  check('200 steps: PNG export still produces a PNG',
    bigPng.content.subarray(1, 4).toString() === 'PNG' && (await page.isHidden('#error')), `${bigPng.content.length} bytes`);
  const bigSvg = await download(page, 'export-svg');
  check('200 steps: SVG export has all nodes', (bigSvg.content.toString().match(/<text /g) || []).length >= 600);
  await page.screenshot({ path: screenshotPath.replace(/\.png$/, '-200-steps.png') });

  await page.setViewportSize({ width: 1400, height: 900 });
  await page.goto('about:blank');
  await page.goto(`${baseUrl}#seed=42&steps=9`);
  await waitForFrames(page, 12);
  await page.screenshot({ path: screenshotPath });

  const ringStyles = await page.evaluate(() => [{ trap: true }, { key_type: 'CLUE' }].map((look) => {
    const node = cy.add({ data: { id: 'probe', type: 'key', envColor: '#000', label: '', w: 40, h: 40, fill: COLORS.key.fill, border: COLORS.key.border, ...look } });
    const style = ['border-color', 'border-width', 'background-gradient-stop-colors'].map((name) => node.style(name)).join(' ');
    node.remove();
    return style.replace(/, ?/g, ',');
  }));
  const keySizes = await page.evaluate(() => {
    const looks = { plain: {}, clue: { key_type: 'CLUE' }, trap: { trap: true } };
    return [{}, { envColor: '#000' }].map((biome) => Object.values(looks).map((look) => {
      const node = cy.add({ data: { id: 'probe', type: 'key', label: '', w: 40, h: 40, fill: COLORS.key.fill, border: COLORS.key.border, ...biome, ...look } });
      const size = node.outerWidth();
      node.remove();
      return size;
    }));
  });
  check('clue and trap keys are as large as any key, with and without a biome',
    keySizes.every((sizes) => new Set(sizes).size === 1), JSON.stringify(keySizes));
  check('trap keys keep a red outline and clues a wide green one inside the border of a biome',
    ringStyles[0].startsWith('rgb(0,0,0) 5px') && ringStyles[0].includes('209,31,26')
      && ringStyles[1].startsWith('rgb(0,0,0) 5px') && ringStyles[1].includes('60,138,54'), ringStyles.join('; '));

  // not every seed draws a trapped chest, and a new production changes which ones do
  for (let seed = 1; seed <= 100 && !(await page.evaluate(() => cy.nodes('[?trapped]').length)); seed += 1) {
    await page.fill('#seed', String(seed));
    await page.click('#generate');
    await page.waitForFunction((n) => document.querySelector('#status-seed').textContent === `Seed ${n}`, seed, { timeout: 15000 });
  }
  const outlines = await page.evaluate(() => cy.nodes('[?trapped]').map((node) => `${node.style('outline-color')} ${node.style('outline-width')}`));
  const [svgFile] = await Promise.all([page.waitForEvent('download'), page.click('#export-svg')]);
  const marks = (require('fs').readFileSync(await svgFile.path(), 'utf8').match(/class="trapped"/g) || []).length;
  check('trapped chests carry a red outline, on screen, in the SVG and in the legend',
    outlines.length > 0 && outlines.every((outline) => outline.includes('209,31,26') && outline.endsWith(' 3px'))
      && marks === outlines.length && (await page.textContent('#legend')).includes('Trapped chest'),
    `${outlines.join('; ')} | svg ${marks}`);

  const disarmBadge = await page.evaluate(() => badge({ type: 'key', reusability: 'REUSABLE', key_type: 'SPARE', disarms: true }));
  check('a disarm key is not labelled as a spare input', disarmBadge === 'REUSE · DISARMS', disarmBadge);

  // 8. Archetype view: list, filters, sorting, detail graph, URL, and the way back to the same generator graph (not
  // seed 42, the default).
  await page.fill('#seed', '7');
  await page.click('#generate');
  await page.waitForFunction(() => document.querySelector('#status-seed').textContent === 'Seed 7', null, { timeout: 15000 });
  await page.click('#views a[data-view="archetypes"]');
  await page.waitForSelector('#rows tr[data-id]');
  const rows = () => page.$$eval('#rows tr[data-id]', (list) => list.map((row) => [...row.cells].map((cell) => cell.textContent)));
  const rowNames = async () => (await rows()).map((row) => row[0]).join();
  const all = await (await fetch(`${baseUrl}api/archetypes`)).json();
  const generated = all.filter((archetype) => archetype.created_by.length);
  check('archetypes: all 96 combinations are listed, unused ones too',
    (await rows()).length === 96 && (await rows()).filter((row) => row.at(-1) === 'unused').length === 96 - generated.length);
  const groups = () => page.$$eval('#rows tr', (list) => list.reduce((all, row) => {
    if (row.className === 'group') all.push([row.textContent, 0]);
    else if (all.length) all.at(-1)[1] += 1;
    return all;
  }, []));
  const shapes = await groups();
  check('archetypes: the list is grouped by graph shape',
    shapes.map(([title, count]) => `${title.split(' · ')[0]}/${count}`).join()
      === 'Two areas 5/5,One area 6/6,No graph yet 85/85', JSON.stringify(shapes.map(([title]) => title)));
  await page.click('#filters button[data-value="two-areas"]');
  check('archetypes: a shape can be filtered', (await rows()).map((row) => row[0]).sort().join() === 'Cipher,Death Trap,Gambit puzzle,Quick Choice,Sequence Lock');
  await page.click('#filters button[data-value="two-areas"]');
  await page.check('#hide-unused');
  check('archetypes: unused combinations can be hidden',
    (await rows()).map((row) => row[0]).sort().join() === generated.map((archetype) => archetype.name).sort().join());
  await page.uncheck('#hide-unused');
  await page.uncheck('#group');
  check('archetypes: grouping can be turned off', (await groups()).length === 0 && (await rows()).length === 96);
  check('archetypes: without grouping or sorting the list is in matrix order',
    (await rowNames()) === all.map((archetype) => archetype.name).join());
  const columnOrders = {
    gate: ['AND', 'OR', 'NAND', 'NOR', 'XOR', 'XNOR'], key_usage: ['Reusable', 'Consumable'], open_mode: ['Permanent', 'Temporary'],
    access: ['Req/Opt', 'Failable'], base_state: ['Closed', 'Open'], status: ['named', 'proposed'],
    production: ['P1', 'P2', 'P3', 'P4', 'P5', 'P6', 'P7a', 'P7b', 'P7c', 'P12a', 'P12b', 'unused'],
  };
  const wrongColumns = [];
  for (const [index, [column, order]] of Object.entries(columnOrders).entries()) {
    await page.click(`#columns th[data-column="${column}"] button`);
    const values = (await rows()).map((row) => row[index + 1]).filter((value, i, list) => value !== list[i - 1]);
    if (values.join('|') !== order.join('|')) wrongColumns.push(`${column}: ${values.join('|')}`);
  }
  check('archetypes: every other column sorts too', !wrongColumns.length, wrongColumns.join('; ').slice(0, 200));
  await page.click('#columns th[data-column="production"] button');
  await page.click('#columns th[data-column="production"] button');
  await page.click('#filters button[data-value="XOR"]');
  await page.click('#filters button[data-value="XNOR"]');
  await page.click('#filters button[data-value="FAILABLE"]');
  const filtered = await rows();
  const counts = await page.$$eval('#filters button', (list) => Object.fromEntries(list
    .map((button) => [button.dataset.value, Number(button.querySelector('small').textContent)])));
  check('archetypes: a filter shows what choosing it would give, its own facet left out',
    [counts.AND, counts.XOR, counts.REQUIRED_OR_OPTIONAL, counts.FAILABLE, counts.CLOSED].join() === '8,8,16,16,8', JSON.stringify(counts));
  check('archetypes: filters combine (either gate, and failable)',
    filtered.length === 16 && filtered.every((row) => ['XOR', 'XNOR'].includes(row[1]) && row[4] === 'Failable'));
  await page.click('#columns th[data-column="name"] button');
  const names = (await rows()).map((row) => row[0]);
  check('archetypes: a column header sorts', names.join() === [...names].sort((a, b) => a.localeCompare(b, 'en')).join());
  await page.click('#columns th[data-column="name"] button');
  check('archetypes: a second click reverses the order', (await rows()).map((row) => row[0]).join() === [...names].reverse().join());
  await page.click('#columns th[data-column="name"] button');
  check('archetypes: a third click restores the matrix order', (await rows()).map((row) => row[0]).join() === filtered.map((row) => row[0]).join());
  await page.click('#reset');
  await page.fill('#search', 'mirror beam');
  check('archetypes: search covers the use cases', (await rows()).some((row) => row[0] === 'Mirror Lock')
    && (await rows()).length < 5, (await rows()).map((row) => row[0]).join());
  await page.fill('#search', 'PLAIN sight');
  check('archetypes: search covers the play pattern, in any case', (await rowNames()) === 'Mirror Lock', await rowNames());
  await page.fill('#search', 'mirror beam');
  await page.click('#rows tr[data-id="mirror-lock"]');
  // where each area's marker sits on its circle; the plan draws circles and markers in the same order
  const areaPlaces = () => page.evaluate(() => {
    const circles = [...document.querySelectorAll('#plan .plan-circle')];
    return [...document.querySelectorAll('#plan .plan-area')].map((area, i) => {
      const [x, centre, radius] = [area.querySelector('circle').cx, circles[i].cx, circles[i].r].map((length) => length.baseVal.value);
      return `${area.dataset.id} ${{ [-radius]: 'left', 0: 'middle', [radius]: 'right' }[x - centre]}`;
    }).join();
  });
  const emptyPlan = await page.evaluate(() => [...document.querySelectorAll('#plan [data-id]')].map((node) => node.dataset.id).join()
    + document.getElementById('plan').textContent);
  check('archetypes: without a graph, a faded area and lock are shown under a notice',
    emptyPlan === 'A0,L1A0' && (await areaPlaces()) === 'A0 left'
    && (await page.$eval('#plan > g', (group) => Number(getComputedStyle(group).opacity))) < 0.5
    && (await page.isVisible('#no-graph')) && (await page.isHidden('#graph-legend')), emptyPlan);
  const text = await page.innerText('#detail');
  await page.evaluate(() => select('gate-lock'));
  const detail = await page.evaluate(() => ({
    markers: ['area', 'lock', 'key'].map((type) => document.querySelectorAll(`#plan .plan-${type}`).length).join(),
    lock: [...document.querySelectorAll('#plan .plan-lock tspan')].map((line) => line.textContent).join(' / '),
  }));
  check('archetypes: the detail shows the pattern and use cases, and the plan of a created one',
    detail.markers === '2,1,2' && detail.lock === 'LOCK OR / starts closed / temporary / req/opt'
    && (await page.isHidden('#no-graph')) && text.includes('Set every input alike') && text.includes('lighting the beam'), `${detail.markers} ${detail.lock}`);
  await page.evaluate(() => select('gate-lock'));
  const shownText = await page.evaluate(() => {
    const archetype = view.archetypes.find(({ id }) => id === 'gate-lock');
    const items = (list) => [...document.querySelectorAll(`${list} li`)].map((item) => item.textContent);
    return {
      shown: [$('detail-details').textContent, $('detail-mechanics').textContent, items('#detail-cases'),
        items('#detail-differs ul'), items('#detail-notes ul')],
      expected: [archetype.details, archetype.mechanics,
        archetype.gate_cases.map((text, index) => `${GATE_CASES[index][0]}: ${text}`),
        archetype.differs_from.map(({ name, text }) => `${name}: ${text}`), archetype.notes],
    };
  });
  check('archetypes: the longer description, its gate cases, differences and notes are shown',
    JSON.stringify(shownText.shown) === JSON.stringify(shownText.expected) && shownText.shown.every((part) => part.length),
    JSON.stringify(shownText.shown));
  // the word is in one field only at a time, so another field's wording can't stand in for it
  const unsearched = await page.evaluate(() => {
    const archetype = view.archetypes.find(({ id }) => id === 'gate-lock');
    const word = 'zzsentinel';
    const fields = { details: word, mechanics: word, gate_cases: [word], differs_from: [{ text: word }], notes: [word] };
    const before = view.query;
    view.query = word;
    const missed = Object.entries(fields)
      .filter(([name, value]) => !matchesQuery({ ...archetype, [name]: value })).map(([name]) => name);
    view.query = before;
    return missed;
  });
  check('archetypes: search covers the longer descriptions', !unsearched.length, unsearched.join());
  await page.fill('#search', ''); // the link's source has to stay listed while its target is filtered out
  await page.check('#hide-unused');
  await page.evaluate(() => select('gate-lock'));
  await page.click('#detail-differs button >> text=Kept-Open Gate');
  const linked = await page.evaluate(() => ({
    name: $('detail-name').textContent, tabbable: document.querySelectorAll('#rows tr[data-id][tabindex="0"]').length,
  }));
  check('archetypes: a link to a neighbour opens it, and the list stays reachable when its row is filtered out',
    linked.name === 'Kept-Open Gate' && linked.tabbable === 1, `${linked.name} ${linked.tabbable}`);
  await page.uncheck('#hide-unused');
  await page.fill('#search', 'mirror beam');
  await page.click('#rows tr[data-id="mirror-lock"]');
  const places = {
    'locked-chest': 'A0 left,A1 middle', 'gate-lock': 'A0 left,A1 right', 'tripwire-trap': 'A0 left,A1 middle',
    'sequence-lock': 'A0 left,A1 middle,A2 right', 'death-trap': 'A0 left,A1 right,A2 middle',
  };
  const misplaced = [];
  for (const [id, expected] of Object.entries(places)) {
    await page.evaluate((selected) => select(selected), id);
    if ((await areaPlaces()) !== expected) misplaced.push(`${id}: ${await areaPlaces()}`);
  }
  check('archetypes: an area marker is across from the lock, or in the middle of an empty circle', !misplaced.length, misplaced.join('; '));
  // [passage, arrowhead at the start, arrowhead at the end, area nearest to the end]
  const passages = (id) => page.evaluate((selected) => {
    select(selected);
    if (selected === 'sequence-lock') $('graph-next').click(); // its core graph leaves the side lock out
    return [...document.querySelectorAll('#plan .plan-passage')].map((passage) => {
      const path = passage.querySelector('path');
      const end = path.getPointAtLength(path.getTotalLength());
      const distance = (area) => Math.hypot(area.querySelector('circle').cx.baseVal.value - end.x, area.querySelector('circle').cy.baseVal.value - end.y);
      const nearest = [...document.querySelectorAll('#plan .plan-area')].sort((a, b) => distance(a) - distance(b))[0];
      return [passage.classList[1], path.hasAttribute('marker-start'), path.hasAttribute('marker-end'), nearest.dataset.id].join(' ');
    }).join();
  }, id);
  check('archetypes: the side lock has an arrowhead at both ends, the way back only at the first area',
    (await passages('sequence-lock')) === 'bypass true true A2' && (await passages('tripwire-trap')) === 'returns false true A0',
    `${await passages('sequence-lock')}; ${await passages('tripwire-trap')}`);
  await page.evaluate(() => select('sequence-lock'));
  check('archetypes: the detail says which production creates it',
    (await page.textContent('#detail-tags')).includes('created by P7a'), await page.textContent('#detail-tags'));
  const gateRows = await page.evaluate(() => Object.fromEntries(view.archetypes.map((archetype) => {
    select(archetype.id);
    return [archetype.combination.gate, [...document.querySelectorAll('#detail-gate strong')].map((mark) => mark.textContent).join('')];
  })));
  check('archetypes: the gate table is right for every gate', JSON.stringify(gateRows) === JSON.stringify({
    AND: '✗✗✗✓', OR: '✗✓✓✓', NAND: '✓✓✓✗', NOR: '✓✗✗✗', XOR: '✗✓✗✗', XNOR: '✓✗✗✓',
  }), JSON.stringify(gateRows));
  await page.evaluate(() => select('mirror-lock'));
  await page.reload();
  await page.waitForSelector('#rows tr[data-id]');
  check('archetypes: the URL restores search and selection',
    (await page.inputValue('#search')) === 'mirror beam' && (await page.textContent('#detail-name')) === 'Mirror Lock');
  await page.fill('#search', 'no such zzz');
  check('archetypes: an empty result says so', (await page.isVisible('#empty')) && (await page.isHidden('#detail')));
  await page.click('#reset');
  await page.click('#rows tr[data-id]');
  await page.keyboard.press('ArrowDown');
  check('archetypes: arrow keys move the selection', (await page.textContent('#detail-name')) === (await rows())[1][0]);
  const selectedIndex = async () => (await rowNames()).split(',').indexOf(await page.textContent('#detail-name'));
  const visited = [];
  for (const key of ['End', 'ArrowUp', 'Home']) {
    await page.keyboard.press(key);
    visited.push(await selectedIndex());
  }
  check('archetypes: End, ArrowUp and Home move the selection', visited.join() === '95,94,0', visited.join());
  await page.click('#filters button[data-value="TEMPORARY"]');
  await page.check('#hide-unused');
  await page.uncheck('#group');
  await page.click('#columns th[data-column="name"] button');
  await page.click('#columns th[data-column="name"] button');
  await page.reload();
  await page.waitForSelector('#rows tr[data-id]');
  check('archetypes: the URL restores filters, hidden unused ones, grouping and sorting',
    (await rowNames()) === 'Tool assist,Quick Choice,Gate Lock,Death Trap,Ambush at the Gate' && (await groups()).length === 0
    && (await page.isChecked('#hide-unused')) && !(await page.isChecked('#group')), await rowNames());
  // a guard outline lies under its marker and is filled, so no line runs through the gap between them
  const badGuards = (plan) => page.evaluate((plan) => [...document.querySelectorAll(`${plan} .guard`)]
    .filter((guard) => guard.previousElementSibling || getComputedStyle(guard).fill === 'none')
    .map((guard) => guard.parentElement.dataset.id), plan);
  // no other curve runs through or close by a side lock's diamond
  const crossedLocks = (plan) => page.evaluate((plan) => [...document.querySelectorAll(`${plan} .plan-lock[data-on]`)]
    .filter((diamond) => {
      const { e: x, f: y } = diamond.transform.baseVal.consolidate().matrix;
      const half = diamond.querySelector('path:not(.guard)').getBBox().width / 2;
      return [...document.querySelectorAll(`${plan} .plan-passage`)].filter((other) => other.dataset.id !== diamond.dataset.on)
        .some((other) => {
          const path = other.querySelector('path');
          return Array.from({ length: 401 }, (_, i) => path.getPointAtLength((path.getTotalLength() * i) / 400))
            .some((point) => Math.abs(point.x - x) + Math.abs(point.y - y) < 2 * half);
        });
    }).map((diamond) => `${diamond.dataset.on} crossed`), plan);
  const plans = [];
  const badMarks = [];
  for (const [archetype, index] of generated.flatMap((entry) => entry.graphs.map((_, i) => [entry, i]))) {
    plans.push(await page.evaluate(({ id, index, nodes, passageCount }) => {
      select(id);
      for (let i = 0; i < index; i += 1) $('graph-next').click();
      const { front, behind, lock } = planLayout(view.archetypes.find((entry) => entry.id === id).graphs[index].graph);
      const circles = [front, ...behind];
      // every circle passes through the lock: the front one on its left, those behind nested on its right
      const touching = circles.every(({ centre, radius }) => centre.y === 0 && Math.abs(centre.x) === radius)
        && front.centre.x < 0 && behind.every(({ centre }) => centre.x > 0)
        && new Set(behind.map(({ radius }) => radius)).size === behind.length;
      const lines = [...document.querySelectorAll('#plan .plan-passage path')].map((path) => Array.from({ length: 101 },
        (_, i) => path.getPointAtLength((path.getTotalLength() * i) / 100)));
      // a passage stays outside every circle, except those around the marker it leads to
      const outside = lines.every((points) => circles.filter(({ centre, radius }) => [points[0], points.at(-1)]
        .every(({ x, y }) => Math.hypot(x - centre.x, y - centre.y) > radius))
        .every(({ centre, radius }) => points.every(({ x, y }) => Math.hypot(x - centre.x, y - centre.y) > radius + 4)));
      // two passages may run close together only near the marker they start at, or on their way to a marker they share
      const ends = (line) => [line[0], line.at(-1)];
      const shared = lines.length < 2 ? []
        : ends(lines[0]).filter((a) => ends(lines[1]).some((b) => Math.hypot(a.x - b.x, a.y - b.y) < 1));
      const approaching = ({ x, y }) => shared.some((end) => Math.hypot(x - end.x, y - end.y) < 150);
      const apart = lines.length < 2 || lines[0].slice(25).filter((a) => !approaching(a))
        .every((a) => lines[1].slice(25).filter((b) => !approaching(b)).every((b) => Math.hypot(a.x - b.x, a.y - b.y) > 4));
      const labels = [...document.querySelectorAll('#plan text')];
      const uncrossed = labels.filter((label) => !label.matches('.lock-id')).every((label) => {
        const box = label.getBBox();
        return lines.every((points) => !points.some(({ x, y }) => x > box.x && x < box.x + box.width && y > box.y && y < box.y + box.height));
      });
      // no circle runs through a key's label
      const rims = [...document.querySelectorAll('#plan .plan-circle')].map((circle) => Array.from({ length: 361 },
        (_, i) => circle.getPointAtLength((circle.getTotalLength() * i) / 360)));
      // line by line: a label's lines differ in width, and only the text itself has to be clear
      const onScreen = document.querySelector('#plan > g').getScreenCTM();
      const offCircles = [...document.querySelectorAll('#plan .plan-key tspan')].every((line) => {
        const box = line.getBoundingClientRect();
        return rims.every((points) => !points.map((point) => point.matrixTransform(onScreen))
          .some(({ x, y }) => x > box.left && x < box.right && y > box.top + 2 && y < box.bottom - 2));
      });
      const texts = labels.map((text) => text.getBoundingClientRect());
      const clear = texts.every((a, i) => texts.slice(i + 1)
        .every((b) => a.right <= b.left || b.right <= a.left || a.bottom <= b.top + 2 || b.bottom <= a.top + 2));
      const panel = document.getElementById('plan').getBoundingClientRect();
      const inside = texts.every((box) => box.left >= panel.left && box.right <= panel.right && box.top >= panel.top && box.bottom <= panel.bottom);
      const drawn = [...document.querySelectorAll('#plan [data-id]')].map((node) => node.dataset.id).sort().join() === nodes
        && lines.length === passageCount;
      const named = !/undefined|(one|two)-area/.test($('graph-caption').textContent + $('detail-shape').textContent);
      return touching && outside && apart && uncrossed && offCircles && clear && inside && drawn && named && Boolean(lock) ? ''
        : `${id} ${index + 1}: ${JSON.stringify({ touching, outside, apart, uncrossed, offCircles, clear, inside, drawn, named })}`;
    }, {
      id: archetype.id, index, nodes: archetype.graphs[index].graph.nodes.map((node) => node.id).sort().join(),
      // a passage in both directions, or a way back with a secret way in beside it, is drawn as one line
      passageCount: new Set(archetype.graphs[index].graph.edges.filter((edge) => ['returns', 'secret'].includes(edge.mode))
        .map((edge) => [edge.source, edge.target].sort().join())).size
        + archetype.graphs[index].graph.nodes.filter((node) => node.bypass).length,
    }));
    const { nodes } = archetype.graphs[index].graph;
    const keys = nodes.some((node) => node.bypass) ? nodes.filter((node) => node.type === 'key') : [];
    const wrong = await page.evaluate((keys) => keys.filter(({ id, lock }) => (
      !document.querySelector(`#plan [data-id="${id}"] tspan`).textContent.endsWith(`→ ${lock}`)
      || ![...document.querySelectorAll('#plan .lock-id')].some((text) => text.textContent === lock)
    )).map(({ id }) => id), keys);
    wrong.push(...await badGuards('#plan'), ...await crossedLocks('#plan'));
    if (wrong.length) badMarks.push(`${archetype.id} ${index + 1}: ${wrong.join()}`);
  }
  const badPlans = plans.filter(Boolean);
  check('archetypes: beside a side lock every key names its lock, and every guard lies under its marker',
    !badMarks.length, badMarks.slice(0, 3).join(' | '));
  check('archetypes: every plan draws all nodes, circles touch at the lock, passages and labels stay clear of each other',
    plans.length === 38 && !badPlans.length, badPlans.slice(0, 3).join(' | '));
  const lone = await page.evaluate(() => {
    // one direction of a passage, with nothing leading back: the plan has no way to draw it
    const { graph } = view.archetypes.find((entry) => entry.id === 'tool-assist').graphs[1];
    const back = graph.edges.find((edge) => edge.mode === 'secret');
    try {
      drawCirclePlan(document.createElementNS('http://www.w3.org/2000/svg', 'svg'),
        { ...graph, edges: graph.edges.filter((edge) => edge !== back) }, { lockLabels: () => [], keyLabels: () => [] });
      return 'drawn';
    } catch (error) {
      return error.message;
    }
  });
  check('archetypes: a one-way secret passage with nothing leading back is an error, not left out',
    lone.startsWith('No way to draw the one-way secret passage'), lone);
  const shown = () => page.evaluate(() => [$('carousel').hidden ? 'no carousel' : $('graph-position').textContent,
    $('graph-caption').textContent, $('detail-shape').textContent].join(' | '));
  await page.evaluate(() => select('pull-a-pin'));
  check('archetypes: an archetype without a graph has no carousel', (await shown()).startsWith('no carousel'), await shown());
  await page.evaluate(() => select('sequence-lock'));
  const turns = [await shown()];
  await page.click('#graph-previous');
  turns.push(await shown());
  await page.click('#graph-next');
  await page.click('#graph-next');
  turns.push(await shown());
  check('archetypes: the carousel starts at the core graph, turns both ways and wraps around', turns.join('\n') === [
    'Graph 1 of 6 | The core of what P7a builds from area A0, without the side lock. The side lock is there because'
      + ' the goal lies behind the lock: who fails takes the long way. | Two areas',
    'Graph 6 of 6 | Built by P7ao, starting from area A0; then P15 adds a side lock as a shortcut, with its key behind the lock. | Two areas, side lock and one-way back',
    'Graph 2 of 6 | Built by P7a, starting from area A0. | Two areas, side lock',
  ].join('\n'), turns.join(' // '));
  await page.evaluate(() => select('death-trap'));
  await page.click('#graph-next');
  const keyLooks = await page.$$eval('#plan .plan-key', (keys) => keys.map((key) => {
    const { fill, stroke, strokeWidth } = getComputedStyle(key.querySelector('circle'));
    const radii = [...key.querySelectorAll('circle')].map((circle) => circle.r.baseVal.value).join('+');
    return [[...key.querySelectorAll('tspan')].map((line) => line.textContent).join(' '), fill, stroke, strokeWidth, radii].join('/');
  }).sort());
  check('archetypes: a trap key has a red outline and tag, a clue a hole, both in the size of any key', keyLooks.join() === [
    'K1 reusable, trap/rgb(209, 31, 26)/rgb(246, 245, 242)/2px/11+7',
    'K2 clue/rgb(60, 138, 54)/rgb(246, 245, 242)/2px/11+4',
  ].join(), keyLooks.join());
  await page.evaluate(() => select('tool-assist'));
  await page.click('#graph-next');
  await page.reload();
  await page.waitForSelector('#rows tr[data-id]');
  check('archetypes: the URL restores the shown graph',
    (await page.textContent('#detail-name')) === 'Tool assist' && (await shown()).startsWith('Graph 2 of 3'), await shown());
  await page.evaluate(() => select('ambush-at-the-gate'));
  check('archetypes: another archetype starts at its first graph, and shows the ambush key',
    (await shown()).startsWith('Graph 1 of 3') && (await page.textContent('#plan .plan-key')) === 'K1consumable' && Boolean(await page.$('#plan .plan-key .guard')),
    `${await shown()} ${await page.textContent('#plan .plan-key')}`);
  await page.evaluate(() => select('sequence-lock'));
  await page.screenshot({ path: screenshotPath.replace(/\.png$/, '-archetypes.png') });
  await page.setViewportSize({ width: 1024, height: 700 });
  const small = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight]);
  check('archetypes: the page fits a small window', small.join() === '1024,700', small.join());
  const cut = [];
  for (const width of [1024, 1279, 1280, 1400]) {
    await page.setViewportSize({ width, height: 700 });
    if (await page.$eval('#list', (list) => list.scrollWidth > list.clientWidth)) cut.push(width);
  }
  check('archetypes: every column is visible from 1024 px up', !cut.length, cut.join());
  await page.setViewportSize({ width: 1024, height: 700 });
  await page.screenshot({ path: screenshotPath.replace(/\.png$/, '-archetypes-small.png') });
  await page.click('#views a[data-view="generator"]');
  await waitForFrames(page, 12);
  check('the generator link returns to the same graph', (await page.textContent('#status-seed')) === 'Seed 7');
  await page.click('#views a[data-view="archetypes"]');
  await page.waitForSelector('#rows tr[data-id]');
  check('the archetypes link returns to the same list', (await rowNames()).startsWith('Tool assist,Quick Choice,Gate Lock'), await rowNames());

  await page.goto(`${baseUrl}archetypes.html#id=locked-chest`);
  await page.waitForSelector('#detail-complexities button');
  const chest = await page.$$eval('#detail-complexities dd', (terms) => terms.map((term) => term.textContent));
  check('archetypes: the detail names what it is applied as and can receive', chest.join(' / ')
    === 'New way, Lock moved deeper, Key locked away, Trapped container / Lock moved deeper, Key locked away, One more key, Added clue, Spent key, Two-lock bypass, Return shortcut, Far-end drop',
    chest.join(' / '));
  await page.click('#detail-complexities button:text("One more key")');
  check('complexities: a link from an archetype selects it in its list, without the filters',
    (await page.textContent('#complexity-name')) === 'One more key' && (await page.isHidden('#browser'))
    && (await page.isHidden('#filters')) && (await page.$$('#complexity-rows tr[data-id]')).length === 23);
  await page.click('#complexity-rows tr[data-id="shared-supply"]');
  const onlyFor = await page.textContent('#complexity-only-for');
  await page.click('#complexity-rows tr[data-id="new-way"]');
  check('complexities: a limit to some keys or locks is said, and only where there is one',
    onlyFor === 'Only for: consumable keys.' && (await page.textContent('#complexity-only-for')) === '', onlyFor);
  await page.click('#complexity-rows tr[data-id="one-more-key"]');
  await page.screenshot({ path: screenshotPath.replace(/\.png$/, '-complexities.png') });
  const undrawn = [];
  const mislabelled = [];
  const newGuards = [];
  const lockLooks = {};
  const keyColours = {};
  for (const id of await page.$$eval('#complexity-rows tr[data-id]', (rows) => rows.map((row) => row.dataset.id))) {
    await page.click(`#complexity-rows tr[data-id="${id}"]`);
    const variants = await page.evaluate(() => view.complexities.find((entry) => entry.id === view.complexity).graphs.length);
    for (const [index, plan] of ['#complexity-plan', '#complexity-plan-2'].entries()) {
      const [drawn, nodes] = await page.evaluate(([plan, index]) => [document.querySelectorAll(`${plan} [data-id]`).length,
        view.complexities.find((entry) => entry.id === view.complexity).graphs[index]?.nodes.length || 0], [plan, index]);
      if (drawn !== nodes) undrawn.push(`${id} ${index + 1}: ${drawn}/${nodes}`);
      if ((await page.isVisible(plan)) !== index < variants) undrawn.push(`${id} ${index + 1}: shown wrongly`);
      if (index >= variants) continue;
      await page.locator(plan).screenshot({ path: screenshotPath.replace(/\.png$/, `-complexity-${id}-${index + 1}.png`) });
      const wrong = await page.evaluate(([plan, index]) => view.complexities.find((entry) => entry.id === view.complexity)
        .graphs[index].nodes.filter((node) => node.opens && document.querySelector(`${plan} [data-id="${node.id}"] tspan`)
          .textContent !== `${node.label} → ${node.opens.join(', ')}`).map((node) => node.id), [plan, index]);
      wrong.push(...await badGuards(plan), ...await crossedLocks(plan));
      if (wrong.length) mislabelled.push(`${id} ${index + 1}: ${wrong.join()}`);
    }
    const orange = await page.$$eval('#complexity-plan .new-guard .guard', (guards) => guards
      .map((guard) => getComputedStyle(guard).stroke));
    newGuards.push(...orange.map((stroke) => `${id} ${stroke}`));
    if (['one-more-key', 'guarded-approach'].includes(id)) {
      lockLooks[id] = await page.$eval('#complexity-plan .plan-lock > path:not(.guard)',
        (diamond) => `${getComputedStyle(diamond).fill} ${getComputedStyle(diamond).stroke}`);
    }
    const keyFills = { 'one-more-key': '.plan-key:not(.added) > circle', 'guarded-key': '.plan-key > circle:not(.guard)',
      'spent-key': '.plan-key.changed > circle' };
    if (keyFills[id]) {
      keyColours[id] = await page.$$eval(`#complexity-plan ${keyFills[id]}`, (circles) => circles
        .map((circle) => getComputedStyle(circle).fill).join(' in '));
    }
  }
  check('complexities: every graph draws all its nodes', !undrawn.length, undrawn.join('; '));
  check('complexities: keys name the locks they open, and every guard lies under its marker',
    !mislabelled.length, mislabelled.join('; '));
  check('complexities: a guard around what was there already is orange',
    newGuards.join() === ['guarded-key', 'guarded-approach'].map((id) => `${id} rgb(217, 119, 6)`).join(), newGuards.join('; '));
  check('complexities: a guarded key stays a key, and a spent one shows the key it was in its middle',
    keyColours['guarded-key'] === keyColours['one-more-key'].split(' in ')[0]
    && keyColours['spent-key'] === `rgb(245, 158, 11) in ${keyColours['guarded-key']}`, JSON.stringify(keyColours));
  check('complexities: the lock Guarded approach guards keeps the colour of an existing lock',
    lockLooks['guarded-approach'] === lockLooks['one-more-key'], JSON.stringify(lockLooks));
  await page.click('#complexity-rows tr[data-id="disarm-key"]');
  await page.click('#complexity-links button');
  check('complexities: a link to an archetype opens it',
    (await page.textContent('#detail-name')) === 'Death Trap' && (await page.isVisible('#browser')));

  // a failed load, on a page of its own: the browser logs the failed request as an error
  const failing = await browser.newPage();
  const failingErrors = [];
  failing.on('pageerror', (error) => failingErrors.push(error.message));
  await failing.route('**/api/archetypes', (route) => route.fulfill({ status: 500, body: 'boom' }));
  await failing.goto(`${baseUrl}archetypes.html`);
  await failing.waitForSelector('#error:not([hidden])');
  check('archetypes: a failed load shows the error and no dead controls',
    (await failing.isHidden('#browser')) && (await failing.isHidden('#search')) && (await failing.isHidden('#reset'))
    && (await failing.isVisible('#views')) && !failingErrors.length, failingErrors.join(' | '));
  await failing.close();

  check('no console errors or warnings', consoleProblems.length === 0, consoleProblems.slice(0, 3).join(' | '));

  await browser.close();
  process.exit(failures);
})().catch((error) => {
  console.log(`FAIL check crashed: ${error.message}`);
  process.exit(100);
});
