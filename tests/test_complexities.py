from dataclasses import replace

import pytest
import yaml

import archetypes
import complexities
from archetype_view import archetype_list, complexity_list
from complexity_graphs import GRAPHS
from lock_and_key_productions import PRODUCTIONS
from lock_and_key_productions.rules import steps_back
from main import generate
from nodes import KeyType

CATALOGUE = archetypes.load()
COMPLEXITIES = complexities.load(CATALOGUE, PRODUCTIONS)
IMPLEMENTED = {id: entry for id, entry in COMPLEXITIES.items() if entry.status == 'implemented'}
# enough for every production to meet everything it can be done to
SEEDS, STEPS = range(800), 25
SKIPS = {'bypass': 'two-lock-bypass', 'return': 'return-shortcut', 'drop': 'far-end-drop'}

DRAWINGS = [(id, drawn) for id, variants in GRAPHS.items() for drawn in variants]


def areas_of(G, node):
    return {p for p in G.predecessors(node) if G.edges[p, node]['mode'] == 'access' and G.nodes[p]['type'] == 'access'}


def target(G, lock):
    """What a lock counts as in the typed links; None for the entrance."""
    if G.nodes[lock].get('bypass'):
        return 'side-lock'
    archetype = archetypes.lock_archetype(CATALOGUE, G, lock)
    return archetype and archetype.id


def skipped_locks(G, skip):
    """The locks a skip is made for: the two in front of where a bypass leads, or the one in front of a key's area."""
    if G.nodes[skip]['intent'] == 'bypass':
        [area] = [s for s in G.successors(skip) if G.nodes[s]['type'] == 'access']
        return [lock for lock, _, _ in steps_back(G, area)[:2]]
    [key] = G.nodes[skip]['keys']
    [area] = areas_of(G, key)
    return [steps_back(G, area)[0][0]]


def effects(before, G):
    """What one production did, as (complexity id, target) pairs, read off the graph before and after it."""
    new = set(G.nodes) - set(before.nodes)
    new_locks = {node for node in new if G.nodes[node]['type'] == 'lock'}
    moved = [node for node, data in before.nodes(data=True)
             if node in G and data['type'] != 'access' and areas_of(before, node) != areas_of(G, node)]
    secret = lambda H: {(u, v) for u, v, mode in H.edges(data='mode') if mode == 'secret'}
    added_passages, removed_passages = secret(G) - secret(before), secret(before) - secret(G)
    found = []

    for lock in new_locks:
        if G.nodes[lock].get('guarded'):
            found.append(('guarded-approach', target(G, lock)))
        if 'skip' in G.nodes[lock]:
            found += [(SKIPS[G.nodes[lock]['intent']], target(G, skipped)) for skipped in skipped_locks(G, lock)]
            continue
        if G.nodes[lock].get('bypass'):
            if removed_passages:
                found.append(('side-lock-instead-of-passage', 'secret-passage'))
            else:  # it leads on from the fail area of the lock that was failed
                [outer] = areas_of(G, lock)
                [failed] = [p for p in G.predecessors(outer) if G.nodes[p]['type'] == 'lock']
                found.append(('long-way-from-fail-area', target(G, failed)))
            continue
        if added_passages and removed_passages:
            found.append(('passage-moved-deeper', 'secret-passage'))
        elif not moved:
            found.append(('new-way', 'new-area'))
        for node in moved:
            data = G.nodes[node]
            if data['type'] == 'lock':
                found.append(('lock-moved-deeper', target(G, node)))
            elif data.get('role') == 'goal':
                found.append(('key-locked-away', 'goal-key'))
            elif data.get('trap'):
                found.append(('trapped-container', target(G, data['lock'])))
            else:
                found.append(('key-locked-away', target(G, data['lock'])))

    for key in new - new_locks:
        data = G.nodes[key]
        if data['type'] != 'key':
            continue
        lock = data['lock']
        if data.get('guarded'):
            found.append(('guarded-key', target(G, lock)))
        if data['key_type'] == KeyType.CLUE:
            found.append(('added-clue', target(G, lock)))
        elif data.get('disarms'):
            found.append(('disarm-key', target(G, lock)))
        elif lock not in new_locks:
            found.append(('one-more-key', target(G, lock)))

    for node, data in before.nodes(data=True):
        if node in G and data['type'] == 'key' and G.nodes[node].get('intent') != data.get('intent'):
            found.append(('spent-key', target(G, data['lock'])))

    if added_passages and not removed_passages:
        [(_, behind)] = [(u, v) for u, v in added_passages if G.edges[u, v]['entrance']]
        [lock] = [p for p in G.predecessors(behind) if G.nodes[p]['type'] == 'lock' and not G.nodes[p].get('bypass')]
        found.append(('secret-passage-around-a-lock', target(G, lock)))
    return found


@pytest.fixture(scope='module')
def observed():
    """What the productions did over many generated graphs: (complexity, target) pairs per production, the archetypes
    of the new locks per production, and the productions that moved a guarded key."""
    done = {name: set() for name in PRODUCTIONS}
    created = {name: set() for name in PRODUCTIONS}
    moved_guarded = set()

    def watched(production):
        def build(G, rng, match):
            before = G.copy()
            # node sets are changed in place
            for _, data in before.nodes(data=True):
                data.update({field: set(data[field]) for field in ('keys', 'locks') if field in data})
            production.build(G, rng, match)
            done[production.name].update(effects(before, G))
            created[production.name].update(target(G, lock) for lock in set(G.nodes) - set(before.nodes)
                                            if G.nodes[lock]['type'] == 'lock' and not G.nodes[lock].get('bypass'))
            if any(data.get('guarded') and areas_of(before, node) != areas_of(G, node)
                   for node, data in before.nodes(data=True)):
                moved_guarded.add(production.name)
        return replace(production, build=build)

    with pytest.MonkeyPatch.context() as patch:
        for name, production in list(PRODUCTIONS.items()):
            patch.setitem(PRODUCTIONS, name, watched(production))
        for seed in SEEDS:
            generate(seed, STEPS, environment_biomes=False, encounter_biomes=False)
    return done, created, moved_guarded


def test_the_typed_links_are_what_the_productions_do(observed):
    done, _, _ = observed
    pairs = {(name, complexity, what) for name, found in done.items() for complexity, what in found}
    linked = {complexity for _, complexity, _ in pairs}
    assert linked == set(IMPLEMENTED)
    for id, entry in IMPLEMENTED.items():
        assert {name for name, complexity, _ in pairs if complexity == id} == set(entry.productions), id
        assert {what for _, complexity, what in pairs if complexity == id} - {None} == set(entry.archetypes), id


def test_every_production_does_something_a_complexity_names(observed):
    done, _, _ = observed
    assert [name for name, found in done.items() if not found] == []


def test_the_view_derives_what_applies_each_enclose_complexity(observed):
    _, created, _ = observed
    listed = {entry['id']: entry for entry in complexity_list()}
    for id, entry in IMPLEMENTED.items():
        expected = set().union(*(created[name] for name in entry.productions)) if entry.group == 'enclose' else set()
        assert {link['id'] for link in listed[id]['applied_by']} == expected, id


def test_no_production_moves_anything_guarded(observed):
    _, _, moved_guarded = observed
    assert not moved_guarded


def test_archetypes_and_complexities_link_both_ways():
    listed = {entry['id']: entry for entry in complexity_list()}
    for archetype in archetype_list():
        assert {link['id'] for link in archetype['applied_as']} == {
            id for id, entry in listed.items() if archetype['id'] in {link['id'] for link in entry['applied_by']}}
        assert {link['id'] for link in archetype['can_receive']} == {
            id for id, entry in listed.items() if archetype['id'] in {link['id'] for link in entry['targets']}}
    chest = next(entry for entry in archetype_list() if entry['id'] == 'locked-chest')
    assert [link['name'] for link in chest['applied_as']] == [
        'New way', 'Lock moved deeper', 'Key locked away', 'Trapped container']


def test_proposed_complexities_have_only_a_line_and_candidates():
    proposed = [entry for entry in COMPLEXITIES.values() if entry.status == 'proposed']
    assert len(proposed) == 6
    assert all(not (entry.productions or entry.archetypes or entry.notes) for entry in proposed)


def entries():
    return yaml.safe_load(complexities.DEFAULT_PATH.read_text(encoding='utf-8'))


def test_a_production_without_a_complexity_fails():
    with pytest.raises(complexities.ComplexityError, match='P99.*belong to no complexity'):
        complexities.parse(entries(), CATALOGUE, [*PRODUCTIONS, 'P99'])


@pytest.mark.parametrize('change, message', [
    ({'group': 'other'}, 'group'), ({'productions': ['P99']}, 'unknown productions'),
    ({'archetypes': ['chest']}, 'unknown archetypes'), ({'productions': []}, 'needs productions'),
    ({'candidates': ['siren']}, 'unknown candidates'), ({'status': 'proposed'}, 'do not belong'),
    ({'play_pattern': ''}, 'missing'), ({'name': 'Disarm key'}, 'two complexities'),
])
def test_a_broken_entry_is_rejected(change, message):
    broken = entries()
    broken[0] |= change
    with pytest.raises(complexities.ComplexityError, match=message):
        complexities.parse(broken, CATALOGUE, PRODUCTIONS)


def test_every_complexity_has_a_graph_that_marks_what_it_adds():
    assert set(GRAPHS) == set(COMPLEXITIES)
    for id, graph in DRAWINGS:
        marks = ('added', 'new_end', 'new_guard', 'changed')
        assert any(item.get(mark) for item in graph['nodes'] + graph['edges'] for mark in marks), id
        ids = {node['id'] for node in graph['nodes']}
        assert len(ids) == len(graph['nodes']), id
        assert all({edge['source'], edge['target']} <= ids for edge in graph['edges']), id


def test_a_schematic_passage_goes_both_ways():
    for id, graph in DRAWINGS:
        secret = {(edge['source'], edge['target']) for edge in graph['edges'] if edge['mode'] == 'secret'}
        assert secret == {(target, source) for source, target in secret}, id


def test_the_side_lock_instead_of_a_passage_has_its_key_behind_it():
    graph = GRAPHS['side-lock-instead-of-passage'][0]
    [key] = [node for node in graph['nodes'] if node['type'] == 'key']
    assert {'source': 'A1', 'target': key['id'], 'mode': 'access'} in graph['edges']


def test_every_drawn_passage_says_which_side_it_is_secret_from():
    edges = [edge for _, drawn in DRAWINGS for edge in drawn['edges']]
    sides = [edge.get('secret_from') for edge in edges if edge['mode'] == 'secret']
    assert sides and set(sides) == {'outside'}


# the locks each drawn key opens, wherever a drawing has more than one lock
OPENS = {
    'lock-moved-deeper': {'K1': ['L2']},
    'passage-moved-deeper': {},
    'side-lock-instead-of-passage': {'K1': ['L2']},
    'long-way-from-fail-area': {'K1': ['L2'], 'K2': ['L2']},
    'two-lock-bypass': {'K1': ['L3']},
    'return-shortcut': {'K1': ['L1'], 'K2': ['L2']},
    'far-end-drop': {'K1': ['L4']},
    'borrowed-key': {'K1': ['L1', 'L2']},
    'same-key-shortcut': {'K1': ['L2', 'L3']},
    'shared-key': {'K1': ['L1', 'L2']},
    'shared-supply': {'K1': ['L1', 'L2'], 'K2': ['L1', 'L2']},
}


def test_every_drawn_key_names_its_locks_where_there_is_more_than_one():
    named = [(id, {node['id']: node.get('opens') for node in drawn['nodes'] if node['type'] == 'key'})
             for id, drawn in DRAWINGS if sum(node['type'] == 'lock' for node in drawn['nodes']) > 1]
    assert dict(named) == OPENS
    assert all(keys == OPENS[id] for id, keys in named)


def test_guarded_approach_adds_only_the_guard():
    drawn = GRAPHS['guarded-approach'][0]
    assert not any(item.get('added') or item.get('new_end') for item in drawn['nodes'] + drawn['edges'])
    assert [node['id'] for node in drawn['nodes'] if node.get('new_guard')] == ['L1']


def test_far_end_drop_is_drawn_both_ways():
    locks = [[node for node in drawn['nodes'] if node.get('bypass')] for drawn in GRAPHS['far-end-drop']]
    assert [bool(node.get('one_way')) for [node] in locks] == [False, True]
    hubs = [next(edge['source'] for edge in drawn['edges'] if edge['target'] == node['id'] and edge['mode'] == 'access')
            for drawn, [node] in zip(GRAPHS['far-end-drop'], locks)]
    assert hubs == ['A0', 'A3']


def test_the_guarded_and_the_spent_key_were_there_already():
    [guarded] = [node for node in GRAPHS['guarded-key'][0]['nodes'] if node['type'] == 'key']
    assert guarded['guarded'] and guarded['new_guard'] and not guarded.get('added')
    [spent] = [node for node in GRAPHS['spent-key'][0]['nodes'] if node.get('changed')]
    assert spent['key_type'] == 'CLUE' and not spent.get('added')
