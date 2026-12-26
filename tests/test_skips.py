"""Skips (P14 to P16): ways past locks, on generated graphs and by hand."""
from random import Random

import networkx as nx
import pytest

import archetypes
from lock_and_key_productions import PRODUCTIONS
from lock_and_key_productions.rules import costly_to_pass_again, steps_back
from main import ARCHETYPES, base_graph, generate
from nodes import AccessMode, KeyType, LockState, OpenMode, Reusability
from story_export import graph_to_json
from tests.test_productions import reachable_keys_when_every_failable_lock_fails

GRAPHS = [generate(seed, 25, environment_biomes=False, encounter_biomes=False) for seed in range(300)]


def apply(*names, G=None, seed=0):
    G = base_graph() if G is None else G
    for name in names:
        assert PRODUCTIONS[name].apply(G, Random(seed), allow_rare=True), name
        archetypes.tag_locks(ARCHETYPES, G)
    return G


def skips(G):
    """(lock, key, area it starts in, area it leads to) of every skip."""
    for lock, data in G.nodes(data=True):
        if data['type'] == 'lock' and 'skip' in data:
            [start] = [p for p in G.predecessors(lock) if G.nodes[p]['type'] == 'access']
            [end] = G.successors(lock)
            [key] = data['keys']
            yield lock, key, start, end


def two_locks():
    """A0 > L2 > A2 > L1 > A1: two chests in a row."""
    return apply('P1a', 'P1b')


def three_locks():
    """Three chests in a row, and a second chest in the first area."""
    G = apply('P1a', 'P1b', 'P1b')
    PRODUCTIONS['P1a'].build(G, Random(0), {'area': 'A0'})
    archetypes.tag_locks(ARCHETYPES, G)
    return G


def test_no_skip_is_ever_needed():
    for G in GRAPHS:
        without = G.copy()
        removed = {node for lock, key, _, _ in skips(G) for node in (lock, key)}
        without.remove_nodes_from(removed)
        for _, data in without.nodes(data=True):
            data.update({field: data[field] - removed for field in ('keys', 'locks') if field in data})
        assert (reachable_keys_when_every_failable_lock_fails(without)
                == reachable_keys_when_every_failable_lock_fails(G) - removed)


def stays_passable(G, lock):
    """Once passed, the lock can be passed again: it stays open or no key that opens it is used up."""
    return (G.nodes[lock]['open_mode'] == OpenMode.PERMANENT
            or all(data['reusability'] == Reusability.REUSABLE or data['key_type'] == KeyType.CLUE or data.get('trap')
                   for data in (G.nodes[key] for key in G.nodes[lock]['keys'])))


def test_a_temporary_lock_stays_passable_only_while_no_key_is_used_up():
    G = two_locks()
    G.nodes['L1']['open_mode'] = OpenMode.TEMPORARY
    assert not stays_passable(G, 'L1')
    for key in G.nodes['L1']['keys']:
        G.nodes[key]['reusability'] = Reusability.REUSABLE
    assert stays_passable(G, 'L1')


def test_a_fail_area_is_no_hub_for_a_drop():
    G = three_locks()
    G.nodes['A0']['outcome'] = 'fail'
    assert not PRODUCTIONS['P16'].apply(G, Random(0))


def test_there_is_no_shortcut_back_from_the_inside_of_a_trapped_chest():
    G = apply('P1a')
    G.nodes['L1']['trapped'] = True
    assert not PRODUCTIONS['P15'].apply(G, Random(0))


def passed_between(G, start, end):
    """The locks on the ordinary way from `start` down to `end`; None when `start` is not on the way to `end`."""
    passed = []
    for lock, _, front in steps_back(G, end):
        passed.append(lock)
        if front == start:
            return passed


def test_after_taking_a_skip_the_way_it_skipped_is_still_open_to_the_player():
    """A skip that leads on stays open and starts on the way to where it leads, so what was skipped is reached as before.
    After a one-way drop, every lock back down to the deep area lets the player in again, however later productions
    changed the way."""
    one_way = 0
    for G in GRAPHS:
        for lock, _, start, end in skips(G):
            assert stays_passable(G, lock)
            if not G.nodes[lock].get('one_way'):
                assert passed_between(G, start, end)
                continue
            one_way += 1
            passed = passed_between(G, end, start)
            assert len(passed) >= 3 and all(stays_passable(G, step) for step in passed)
            assert all(G.nodes[behind].get('outcome') != 'fail'
                       for _, behind, _ in steps_back(G, start)[:len(passed)])
    assert one_way > 50


def test_a_skip_is_marked_with_its_intent_and_id_on_lock_key_and_way():
    found = set()
    for G in GRAPHS:
        for lock, key, start, end in skips(G):
            marked = (G.nodes[lock], G.nodes[key], G.edges[start, lock], G.edges[lock, end])
            intent = G.nodes[lock]['intent']
            assert [(data['intent'], data['skip']) for data in marked] == [(intent, lock)] * 4
            assert G.nodes[lock]['anchored'] and G.nodes[key]['anchored']
            found.add(intent)
    assert found == {'bypass', 'return', 'drop'}


@pytest.mark.parametrize('name', ['P14', 'P15', 'P16'])
def test_a_skip_moves_nothing(name):
    G = three_locks()
    before = G.copy()
    apply(name, G=G)
    assert set(before.edges) <= set(G.edges)


def test_a_two_lock_bypass_is_guarded_and_starts_in_front_of_both_locks():
    G = apply('P14', G=two_locks())
    [(lock, key, start, end)] = skips(G)
    assert (start, end) == ('A0', 'A1') and key in G.nodes['A0']['keys']
    assert G.nodes[lock]['guarded'] and G.nodes[key]['guarded']
    assert G.nodes[lock]['lock_state'] == LockState.CLOSED and 'archetype' not in G.nodes[lock]
    assert not PRODUCTIONS['P14'].apply(G, Random(0)), 'one skip into an area is enough'


@pytest.mark.parametrize('change', [{'lock_state': LockState.OPEN}, {'access_mode': AccessMode.FAILABLE},
                                    {'trapped': True}])
def test_a_two_lock_bypass_needs_two_closed_locks_that_cannot_be_failed(change):
    assert not PRODUCTIONS['P14'].apply(apply('P1a'), Random(0)), 'one lock is not enough'
    G = two_locks()
    G.nodes['L1'].update(change)
    assert not PRODUCTIONS['P14'].apply(G, Random(0))


def test_generated_two_lock_bypasses_skip_two_locks():
    found = 0
    for G in GRAPHS:
        for lock, _, start, end in skips(G):
            if G.nodes[lock]['intent'] == 'bypass':
                found += 1
                assert len(passed_between(G, start, end)) >= 2
    assert found > 100


def test_a_return_shortcut_has_its_key_behind_the_lock_it_saves():
    G = apply('P1a', 'P15')
    [(lock, key, start, end)] = skips(G)
    assert (start, end) == ('A0', 'A1') and key in G.nodes['A1']['keys']
    assert G.nodes[lock]['open_mode'] == OpenMode.PERMANENT and G.nodes[key]['reusability'] == Reusability.REUSABLE
    assert 'guarded' not in G.nodes[lock] and 'guarded' not in G.nodes[key]
    assert not PRODUCTIONS['P15'].apply(G, Random(0)), 'one skip into an area is enough'


def test_a_lock_that_stays_open_and_uses_up_nothing_gets_no_shortcut():
    G = apply('P1a')
    G.nodes['K1']['reusability'] = Reusability.REUSABLE
    assert not PRODUCTIONS['P15'].apply(G, Random(0))
    G.nodes['L1']['open_mode'] = OpenMode.TEMPORARY
    assert PRODUCTIONS['P15'].apply(G, Random(0))


def test_a_key_from_another_area_makes_a_lock_worth_a_shortcut():
    G = apply('P1a', 'P1c')  # the first chest's key now lies behind a second chest
    G.nodes['K1']['reusability'] = Reusability.REUSABLE
    assert 'K1' not in G.nodes['A0']['keys']
    assert costly_to_pass_again(G, 'L1', 'A0')


@pytest.mark.parametrize('name', ['P5', 'P2a'])
def test_return_shortcuts_go_beside_temporary_locks_but_not_a_tripwire(name):
    assert PRODUCTIONS['P15'].apply(apply(name), Random(0)) == (name == 'P2a')


def test_generated_return_shortcuts_are_behind_costly_locks():
    found = 0
    for G in GRAPHS:
        for lock, key, start, end in skips(G):
            if G.nodes[lock]['intent'] != 'return':
                continue
            found += 1
            assert key in G.nodes[end]['keys'] and G.nodes[end].get('outcome') != 'fail'
            assert passed_between(G, start, end)
    assert found > 100


def drops(G):
    return [skip for skip in skips(G) if G.nodes[skip[0]]['intent'] == 'drop']


def test_the_seed_picks_between_a_one_way_drop_and_a_way_open_both_ways():
    found = set()
    for seed in range(20):
        G = apply('P16', G=three_locks(), seed=seed)
        [(lock, key, start, end)] = drops(G)
        [deep] = [p for p in G.predecessors(key)]
        one_way = G.nodes[lock].get('one_way', False)
        assert (start, end) == ((deep, 'A0') if one_way else ('A0', deep))
        assert G.nodes[lock]['open_mode'] == OpenMode.PERMANENT and G.nodes[key]['reusability'] == Reusability.REUSABLE
        found.add(one_way)
    assert found == {False, True}


def test_a_drop_needs_three_locks_below_a_hub():
    assert not PRODUCTIONS['P16'].apply(apply('P1a', 'P1b', 'P1b'), Random(0)), 'the first area has one lock'
    assert not PRODUCTIONS['P16'].apply(apply('P1a', G=two_locks()), Random(0)), 'two locks deep'


def test_a_drop_is_not_one_way_past_a_lock_that_uses_up_its_key_and_shuts():
    for seed in range(20):
        G = three_locks()
        G.nodes['L1']['open_mode'] = OpenMode.TEMPORARY
        apply('P16', G=G, seed=seed)
        assert not any(G.nodes[lock].get('one_way') for lock, _, _, _ in drops(G))


def test_generated_drops_come_both_ways_and_lead_at_least_three_locks_up():
    found = {False: 0, True: 0}
    for G in GRAPHS:
        for lock, key, start, end in drops(G):
            one_way = G.nodes[lock].get('one_way', False)
            found[one_way] += 1
            deep, hub = (start, end) if one_way else (end, start)
            assert key in G.nodes[deep]['keys']
            assert len(passed_between(G, hub, deep)) >= 3
    assert min(found.values()) > 30


def test_a_skip_reaches_the_export():
    exported = graph_to_json(apply('P14', G=two_locks()))
    edges = [edge for edge in exported['edges'] if 'skip' in edge]
    assert [(edge['mode'], edge['intent']) for edge in edges] == [('access', 'bypass')] * 2
    assert {node['id'] for node in exported['nodes'] if node.get('skip')} == {edges[0]['skip'], 'K3'}
