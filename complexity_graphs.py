"""Schematic graphs of the complexities for the archetype view, in the JSON shape of story_export.py.

They illustrate the idea and are not built by the productions: a new lock comes without its keys, and `added` marks what
the complexity adds. What was there already and is only changed carries `new_guard` (the guard around a lock or key is
new) or `changed` (a key that became a clue). Areas read left to right: `A0 > L1 > A1` is a lock in A0 that opens to A1.
"""


def area(id: str, **data) -> dict:
    return {'id': id, 'type': 'access', **data}


def lock(id: str, label: str = 'LOCK', **data) -> dict:
    return {'id': id, 'type': 'lock', 'label': label, **data}


def key(id: str, inside: str, label: str = 'key', **data) -> dict:
    return {'id': id, 'type': 'key', 'label': label, 'inside': inside, **data}


def graph(chain: list, keys=(), passages=(), side_lock=None) -> dict:
    """`chain` alternates areas and locks, a list in it being the areas behind one lock. `passages` are
    (mode, from, to, added), `side_lock` is (from, to): a second lock that the complexity adds, standing in `from`.
    The mode `way` is an ordinary way drawn outside the row. A key's `opens` names its locks, where there is more than
    one; `side` there stands for the side lock, which takes the next free id."""
    nodes, edges = [], []
    previous = []
    for step in chain:
        step = step if isinstance(step, list) else [step]
        nodes += step
        edges += [{'source': before['id'], 'target': node['id'], 'mode': 'access'} for before in previous
                  for node in step]
        previous = step
    side = f"L{1 + sum(node['type'] == 'lock' for node in nodes)}"
    for node in keys:
        node = dict(node)
        if 'opens' in node:
            node['opens'] = [side if lock_id == 'side' else lock_id for lock_id in node['opens']]
        edges.append({'source': node.pop('inside'), 'target': node['id'], 'mode': 'access'})
        nodes.append(node)
    for mode, source, target, added in passages:
        edges.append({'source': source, 'target': target, 'mode': mode, **({'added': True} if added else {}),
                      **({'secret_from': 'outside'} if mode == 'secret' else {})})
        if mode == 'secret':
            edges.append({**edges[-1], 'source': target, 'target': source})
    if side_lock:
        source, target, *options = side_lock
        # the option `on_line`: the passage stays as an ordinary way, with the new lock drawn on it
        nodes.append(lock(side, 'side lock', bypass=True, added=True, **{option: True for option in options}))
        edges += [{'source': source, 'target': side, 'mode': 'access'},
                  {'source': side, 'target': target, 'mode': 'access'}]
    return {'nodes': nodes, 'edges': edges}


A0, A1, A2 = area('A0'), area('A1'), area('A2')
L1 = lock('L1')
NEW_AREA = area('A1', added=True)
NEW_LOCK = lock('L1', 'new LOCK', added=True)
# a new lock and area behind an existing lock's area
BEYOND = [lock('L2', 'new LOCK', added=True), area('A2', added=True)]


def enclosing(*keys) -> dict:
    """A new lock in front of a new area holding the keys."""
    return graph([A0, NEW_LOCK, NEW_AREA], keys)


def one_lock(*keys, **options) -> dict:
    return graph([A0, L1, A1], keys, **options)


def outcomes(**options) -> dict:
    return graph([A0, L1, [area('A1', outcome='success'), area('A2', outcome='fail')]], **options)


def far_end_drop(side_lock) -> dict:
    return graph([A0, L1, A1, lock('L2'), A2, lock('L3'), area('A3')], [key('K1', 'A3', added=True, opens=['side'])],
                 side_lock=side_lock)


# a complexity with variants has a list of drawings
DRAWN = {
    'new-way': enclosing(),
    # the moved lock's key stays in front, where it was
    'lock-moved-deeper': graph([A0, NEW_LOCK, NEW_AREA, lock('L2'), A2], [key('K1', 'A0', opens=['L2'])]),
    'key-locked-away': enclosing(key('K1', 'A1')),
    'trapped-container': graph([A0, lock('L1', 'container', added=True), {**NEW_AREA, 'bait': True}],
                               [key('K1', 'A1', 'trigger', trap=True)]),
    'passage-moved-deeper': graph([A0, L1, A1, *BEYOND], passages=[('secret', 'A2', 'A0', False)]),
    'one-more-key': one_lock(key('K1', 'A0'), key('K2', 'A0', 'one more key', added=True)),
    'added-clue': one_lock(key('K1', 'A0'), key('K2', 'A0', 'clue', key_type='CLUE', added=True)),
    'spent-key': one_lock(key('K1', 'A0'), key('K2', 'A0', 'spent key', key_type='CLUE', changed=True)),
    'guarded-key': one_lock(key('K1', 'A0', 'guarded key', guarded=True, new_guard=True)),
    'secret-passage-around-a-lock': one_lock(passages=[('secret', 'A0', 'A1', True)]),
    'side-lock-instead-of-passage': one_lock(key('K1', 'A1', added=True, opens=['side']),
                                             side_lock=('A0', 'A1', 'on_line')),
    'long-way-from-fail-area': outcomes(keys=[key('K1', 'A2', added=True, guarded=True, opens=['side']),
                                              key('K2', 'A1', added=True, opens=['side'])],
                                        side_lock=('A2', 'A1', 'on_line', 'guarded')),
    'disarm-key': graph([A0, L1, area('A1', outcome='fail')], [key('K1', 'A1', 'disarm key', added=True)],
                        [('returns', 'A1', 'A0', False)]),
    'two-lock-bypass': graph([A0, L1, A1, lock('L2'), A2], [key('K1', 'A0', added=True, guarded=True, opens=['side'])],
                             side_lock=('A0', 'A2', 'guarded')),
    'return-shortcut': one_lock(key('K1', 'A0', 'consumable key', opens=['L1']), key('K2', 'A1', added=True, opens=['side']),
                                side_lock=('A0', 'A1')),
    # the seed picks: a way open both ways, locked in the hub, or a one-way drop, locked in the deep area
    'far-end-drop': [far_end_drop(('A0', 'A3')), far_end_drop(('A3', 'A0', 'one_way'))],
    # read from the middle: the key in A0 holds the shortcut to A1 open, and the new lock next to it wants it too.
    # Taking it leaves only the longer way to A1.
    'borrowed-key': graph([A1, lock('L1', 'open shortcut'), A0, lock('L2', 'new LOCK', added=True),
                           area('A2', added=True)], [key('K1', 'A0', 'holds it open', opens=['L1', 'L2'])],
                          [('way', 'A0', 'A1', False)]),
    'same-key-shortcut': graph([A0, L1, A1, lock('L2', 'later LOCK'), A2], [key('K1', 'A0', opens=['L2', 'side'])],
                               side_lock=('A0', 'A1')),
    'shared-key': graph([A0, L1, A1, *BEYOND],
                        [key('K1', 'A0', 'shared key', opens=['L1', 'L2'])]),
    'shared-supply': graph([A0, L1, A1, *BEYOND],
                           [key('K1', 'A0', 'supply', opens=['L1', 'L2']),
                            key('K2', 'A0', 'one more supply', added=True, opens=['L1', 'L2'])]),
    'second-source': one_lock(key('K1', 'A0'), key('K2', 'A0', 'second source', added=True)),
    'branching-way': graph([A0, NEW_LOCK, [NEW_AREA, area('A2', added=True)]]),
    'guarded-approach': graph([A0, lock('L1', 'guarded LOCK', guarded=True, new_guard=True), A1], [key('K1', 'A0')]),
}
GRAPHS = {id: drawn if isinstance(drawn, list) else [drawn] for id, drawn in DRAWN.items()}
