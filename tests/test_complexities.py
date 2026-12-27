from dataclasses import replace

import pytest
import yaml

import archetypes
import complexities
from archetype_view import archetype_list, complexity_list
from complexity_graphs import GRAPHS
from lock_and_key_productions import PRODUCTIONS
from main import generate
from nodes import KeyType

CATALOGUE = archetypes.load()
COMPLEXITIES = complexities.load(CATALOGUE, PRODUCTIONS)
IMPLEMENTED = {id: entry for id, entry in COMPLEXITIES.items() if entry.status == 'implemented'}
# enough for every production to meet everything it can be done to
SEEDS, STEPS = range(1000), 25


def areas_of(G, node):
    return {p for p in G.predecessors(node) if G.edges[p, node]['mode'] == 'access' and G.nodes[p]['type'] == 'access'}


def target(G, lock):
    """What a lock counts as in the typed links; None for the entrance."""
    if G.nodes[lock].get('bypass'):
        return 'side-lock'
    archetype = archetypes.lock_archetype(CATALOGUE, G, lock)
    return archetype and archetype.id


def effects(before, G):
    """What one production did, as (complexity id, target) pairs, read off the graph before and after it."""
    new = set(G.nodes) - set(before.nodes)
    new_locks = {node for node in new if G.nodes[node]['type'] == 'lock'}
    moved = [node for node, data in before.nodes(data=True)
             if node in G and data['type'] != 'access' and areas_of(before, node) != areas_of(G, node)]
    secret = lambda H: {(u, v) for u, v, mode in H.edges(data='mode') if mode == 'secret'}
    added_passages, removed_passages = secret(G) - secret(before), secret(before) - secret(G)
    returns = lambda H: {(u, v) for u, v, mode in H.edges(data='mode') if mode == 'returns'}
    found = []

    for lock in new_locks:
        if G.nodes[lock].get('long_way'):
            continue  # the longer way beside a shortcut belongs to the new archetype
        if G.nodes[lock].get('guarded'):
            found.append(('guarded-approach', target(G, lock)))
        if G.nodes[lock].get('bypass'):
            [outer] = areas_of(G, lock)
            if G.nodes[outer].get('outcome') == 'fail':  # the lock that was failed
                [failed] = [p for p in G.predecessors(outer) if G.nodes[p]['type'] == 'lock']
                found.append(('long-way-from-fail-area', target(G, failed)))
            else:
                assert removed_passages
                found.append(('side-lock-instead-of-passage', 'secret-passage'))
            continue
        if added_passages and removed_passages:
            found.append(('passage-moved-deeper', 'secret-passage'))
        elif not moved:
            found.append(('new-way', 'new-area'))
        for node in moved:
            data = G.nodes[node]
            [area] = areas_of(G, node)
            if data['type'] == 'lock':
                found.append(('lock-moved-deeper', target(G, node)))
            elif data.get('role') == 'goal':
                # a lock made for the goal marks the outcome of its areas
                if G.nodes[area].get('outcome') == 'success':
                    found.append(('goal-moved-deeper', 'goal-key'))
                else:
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
        elif lock not in new_locks and not data.get('trap'):
            found.append(('one-more-key', target(G, lock)))

    if added_passages and not removed_passages:
        removed_keys = set(before.nodes) - set(G.nodes)
        if removed_keys:
            [spare] = removed_keys
            found.append(('passage-instead-of-far-side-tool', target(G, before.nodes[spare]['lock'])))
        elif returns(before) - returns(G):
            found.append(('passage-instead-of-way-back', 'way-back'))
        else:
            [(area, behind)] = [(u, v) for u, v in added_passages if G.edges[u, v]['entrance']]
            [lock] = [p for p in G.predecessors(behind) if G.has_edge(area, p)]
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
        # a secret lock is moved deeper only after a passage became one: a chain too rare to meet by chance
        heavy = {name: 1 for name in PRODUCTIONS} | {'P6': 4, 'P9': 4, 'P10': 8, 'P1b': 4}
        for seed in range(300):
            generate(seed, STEPS, weights=heavy, environment_biomes=False, encounter_biomes=False)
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
    assert len(proposed) == 5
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
    for id, graph in GRAPHS.items():
        assert any(item.get('added') or item.get('new_end') for item in graph['nodes'] + graph['edges']), id
        ids = {node['id'] for node in graph['nodes']}
        assert len(ids) == len(graph['nodes']), id
        assert all({edge['source'], edge['target']} <= ids for edge in graph['edges']), id
