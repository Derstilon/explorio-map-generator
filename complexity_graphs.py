"""Schematic graphs of the complexities for the archetype view, in the JSON shape of story_export.py.

They illustrate the idea and are not built by the productions: a new lock comes without its keys, and `added` marks
what the complexity adds. Areas read left to right: `A0 > L1 > A1` is a lock in A0 that opens to A1.
"""


def area(id: str, **data) -> dict:
    return {'id': id, 'type': 'access', **data}


def lock(id: str, label: str = 'LOCK', **data) -> dict:
    return {'id': id, 'type': 'lock', 'label': label, **data}


def key(id: str, inside: str, label: str = 'key', **data) -> dict:
    return {'id': id, 'type': 'key', 'label': label, 'inside': inside, **data}


def graph(chain: list, keys=(), passages=(), side_lock=None) -> dict:
    """`chain` alternates areas and locks, a list in it being the areas behind one lock. `passages` are
    (mode, from, to, added), `side_lock` is (from, to): a second lock that the complexity adds."""
    nodes, edges = [], []
    previous = []
    for step in chain:
        step = step if isinstance(step, list) else [step]
        nodes += step
        edges += [{'source': before['id'], 'target': node['id'], 'mode': 'access'} for before in previous
                  for node in step]
        previous = step
    for node in keys:
        node = dict(node)
        edges.append({'source': node.pop('inside'), 'target': node['id'], 'mode': 'access'})
        nodes.append(node)
    for mode, source, target, added in passages:
        edges.append({'source': source, 'target': target, 'mode': mode, **({'added': True} if added else {}),
                      **({'secret_from': 'outside'} if mode == 'secret' else {})})
        if mode == 'secret':
            edges.append({**edges[-1], 'source': target, 'target': source})
    if side_lock:
        source, target, *on_line = side_lock
        # on_line: the passage stays as an ordinary way, with the new lock drawn on it
        nodes.append(lock('L9', 'side lock', bypass=True, added=True, **({'on_line': True} if on_line else {}),
                          **({'guarded': True} if 'guarded' in on_line else {})))
        edges += [{'source': source, 'target': 'L9', 'mode': 'access'},
                  {'source': 'L9', 'target': target, 'mode': 'access'}]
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


GRAPHS = {
    'new-way': enclosing(),
    'lock-moved-deeper': graph([A0, NEW_LOCK, NEW_AREA, lock('L2'), A2]),
    'key-locked-away': enclosing(key('K1', 'A1')),
    'trapped-container': graph([A0, lock('L1', 'container', added=True), {**NEW_AREA, 'bait': True}],
                               [key('K1', 'A1', 'trigger', trap=True)]),
    'goal-moved-deeper': enclosing(key('K1', 'A1', 'goal')),
    'passage-moved-deeper': graph([A0, L1, A1, *BEYOND], passages=[('secret', 'A2', 'A0', False)]),
    'one-more-key': one_lock(key('K1', 'A0'), key('K2', 'A0', 'one more key', added=True)),
    'added-clue': one_lock(key('K1', 'A0'), key('K2', 'A0', 'clue', key_type='CLUE', added=True)),
    'spent-key': one_lock(key('K1', 'A0'), key('K2', 'A0', 'spent key', key_type='CLUE', added=True)),
    'guarded-key': one_lock(key('K1', 'A0', 'guarded key', added=True, guarded=True)),
    'secret-passage-around-a-lock': one_lock(passages=[('secret', 'A0', 'A1', True)]),
    'side-lock-instead-of-passage': one_lock(key('K1', 'A1', added=True), side_lock=('A0', 'A1', 'on_line')),
    'long-way-from-fail-area': outcomes(keys=[key('K1', 'A2', added=True, guarded=True)],
                                        side_lock=('A2', 'A1', 'on_line', 'guarded')),
    'disarm-key': graph([A0, L1, area('A1', outcome='fail')], [key('K1', 'A1', 'disarm key', added=True)],
                        [('returns', 'A1', 'A0', False)]),
    'two-lock-bypass': graph([A0, L1, A1, lock('L2'), A2], [key('K1', 'A0', added=True, guarded=True)],
                             side_lock=('A0', 'A2', 'guarded')),
    'return-shortcut': one_lock(key('K1', 'A0'), key('K2', 'A1', added=True), side_lock=('A0', 'A1')),
    'far-end-drop': graph([A0, L1, A1, lock('L2'), A2, lock('L3'), area('A3')], [key('K1', 'A3', added=True)],
                          side_lock=('A3', 'A0')),
    # read from the middle: the key in A0 holds the shortcut to A1 open, and the new lock next to it wants it too
    'borrowed-key': graph([A1, lock('L1', 'open shortcut'), A0, lock('L2', 'new LOCK', added=True),
                           area('A2', added=True)], [key('K1', 'A0', 'holds it open')]),
    'shared-key': graph([A0, L1, A1, *BEYOND], [key('K1', 'A0', 'shared key')]),
    'shared-supply': graph([A0, L1, A1, *BEYOND],
                           [key('K1', 'A0', 'supply'), key('K2', 'A0', 'one more supply', added=True)]),
    'second-source': one_lock(key('K1', 'A0'), key('K2', 'A0', 'second source', added=True)),
    'branching-way': graph([A0, NEW_LOCK, [NEW_AREA, area('A2', added=True)]]),
    'guarded-approach': graph([A0, lock('L1', 'guarded LOCK', added=True, guarded=True), A1], [key('K1', 'A0')]),
}
