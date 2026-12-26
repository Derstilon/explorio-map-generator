"""Intent on nodes, and the Spent key complexity (P13)."""
from random import Random

import networkx as nx
import pytest

import archetypes
from biome_injections import EncounterBiomes
from lock_and_key_productions import PRODUCTIONS
from main import ARCHETYPES, base_graph, generate
from nodes import FLAVOUR_POOL_SIZE, AccessMode, KeyType, LockState, LogicGate, OpenMode, Reusability
from story_export import graph_to_json

GRAPHS = [generate(seed, 25) for seed in range(300)]


def apply(*names):
    G = base_graph()
    for name in names:
        assert PRODUCTIONS[name].apply(G, Random(0), allow_rare=True), name
        archetypes.tag_locks(ARCHETYPES, G)
    return G


def spent(G):
    return [node for node, data in G.nodes(data=True) if data.get('intent') == 'spent']


def test_a_chest_with_its_only_key_spent_stands_open_and_keeps_its_archetype():
    G = apply('P1a', 'P13')
    assert spent(G) == ['K1']
    assert G.nodes['K1']['key_type'] == KeyType.CLUE and G.nodes['K1']['anchored']
    assert G.nodes['L1']['lock_state'] == LockState.OPEN
    assert G.nodes['L1']['archetype'] == apply('P1a').nodes['L1']['archetype']


def test_an_and_lock_that_needs_another_key_stays_closed():
    G = apply('P1a', 'P8', 'P13')
    assert len(spent(G)) == 1
    assert G.nodes['L1']['lock_state'] == LockState.CLOSED


def test_a_spent_key_still_counts_for_the_key_usage_of_its_lock():
    G = apply('P1a', 'P8', 'P13')
    [used] = spent(G)
    [other] = G.nodes['L1']['keys'] - {used}
    G.nodes[used]['reusability'], G.nodes[other]['reusability'] = Reusability.CONSUMABLE, Reusability.REUSABLE
    assert archetypes.lock_key_usage(G, 'L1') == Reusability.CONSUMABLE.name


def test_an_or_lock_with_another_working_key_has_no_spent_key():
    G = apply('P3a')
    assert not PRODUCTIONS['P13'].apply(G, Random(0))


def test_an_or_lock_with_one_working_key_opens_and_that_key_is_no_longer_guarded():
    G = apply('P3a')
    working, *others = sorted(key for key in G.nodes['L1']['keys'] if G.nodes[key]['key_type'] != KeyType.CLUE)
    for other in others:
        G.nodes[other]['key_type'] = KeyType.CLUE
    assert PRODUCTIONS['P13'].apply(G, Random(0))
    assert spent(G) == [working] and 'guarded' not in G.nodes[working]
    assert G.nodes['L1']['lock_state'] == LockState.OPEN
    assert G.nodes['L1']['archetype'] == 'pick-your-poison'


def test_a_spent_lock_takes_no_more_keys_and_spends_only_once():
    G = apply('P1a', 'P8', 'P13')
    assert not PRODUCTIONS['P8'].apply(G, Random(0))
    assert not PRODUCTIONS['P13'].apply(G, Random(0))


@pytest.mark.parametrize('name', ['P2a', 'P4', 'P5', 'P6', 'P7ao', 'P7c'])
def test_only_permanent_and_or_locks_that_cannot_be_failed_have_a_spent_key(name):
    G = apply(name)
    assert not PRODUCTIONS['P13'].apply(G, Random(0))


def test_a_key_is_not_spent_when_that_leaves_trap_keys_alone_in_its_area():
    G = apply('P1a', 'P5')
    G.remove_node('K0')
    G.nodes['A0']['keys'].discard('K0')
    assert not PRODUCTIONS['P13'].apply(G, Random(0))


def test_generated_graphs_often_have_a_spent_key_and_only_where_allowed():
    found = 0
    for G in GRAPHS:
        for key in spent(G):
            found += 1
            data = G.nodes[key]
            lock = G.nodes[data['lock']]
            assert data['key_type'] == KeyType.CLUE and 'guarded' not in data
            assert lock['logic_gate'] in (LogicGate.AND, LogicGate.OR)
            assert lock['open_mode'] == OpenMode.PERMANENT and lock['access_mode'] != AccessMode.FAILABLE
            assert not lock.get('trapped') and not lock.get('bypass')
            if lock['logic_gate'] == LogicGate.OR:
                assert all(G.nodes[other]['key_type'] == KeyType.CLUE for other in lock['keys'])
            inputs = [other for other in lock['keys'] if G.nodes[other]['key_type'] != KeyType.CLUE]
            assert lock['lock_state'] == (LockState.OPEN if lock['logic_gate'] == LogicGate.OR or not inputs
                                          else LockState.CLOSED)
            assert sum(G.nodes[other].get('intent') == 'spent' for other in lock['keys']) == 1
    assert found > 100


def test_a_key_can_be_spent_away_from_its_lock():
    G = apply('P1a', 'P1c', 'P13')
    [key] = spent(G)
    lock = G.nodes[key]['lock']
    area = next(area for area in G.predecessors(key) if G.nodes[area]['type'] == 'access')
    assert not G.has_edge(area, lock)


def test_intent_stays_on_its_node_and_reaches_the_export():
    G = apply('P1a', 'P13')
    assert [node for node, data in G.nodes(data=True) if 'intent' in data] == ['K1']
    exported = {node['id']: node for node in graph_to_json(G)['nodes']}
    assert exported['K1']['intent'] == 'spent'


@pytest.mark.parametrize('intent, themes', [({}, FLAVOUR_POOL_SIZE), ({'intent': 'spent'}, FLAVOUR_POOL_SIZE - 1)])
def test_an_intent_takes_a_place_in_the_flavor_pool(intent, themes):
    # every theme starts somewhere else and spreads to the one area they share
    G = nx.DiGraph()
    G.add_node('A0', **intent)
    G.add_edges_from((('A0', node) for node in ('L1', 'L2', 'L3')), mode='access')
    EncounterBiomes.apply_encounter_biomes(G, Random(0))
    assert len(G.nodes['A0']['enc_biome']) == themes
