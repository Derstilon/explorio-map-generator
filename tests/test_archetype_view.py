import json

import pytest

from archetype_view import archetype_list
from archetypes import DIMENSIONS
from main import ARCHETYPES, generate


@pytest.fixture(scope='module')
def listed():
    return {archetype['id']: archetype for archetype in archetype_list()}


@pytest.fixture(scope='module')
def drawn(listed):
    return {id: archetype for id, archetype in listed.items() if archetype['graphs']}


def all_graphs(drawn):
    return [(id, entry) for id, archetype in drawn.items() for entry in archetype['graphs']]


def test_only_archetypes_a_production_creates_have_graphs(listed):
    for archetype in listed.values():
        created = bool(archetype['created_by'])
        assert [bool(archetype['graphs']), archetype['shape'] is not None] == [created] * 2


def test_every_archetype_is_listed_in_matrix_order_and_serialises(listed):
    assert list(listed) == [archetype.id for archetype in ARCHETYPES]
    json.dumps(archetype_list())
    for archetype in ARCHETYPES:
        entry = listed[archetype.id]
        assert (entry['name'], entry['status'], entry['play_pattern'], entry['unusable_reason'], entry['examples']) == (
            archetype.label, archetype.status, archetype.play_pattern, archetype.unusable_reason, list(archetype.examples))


def test_each_graph_shows_a_lock_with_the_archetypes_combination(drawn):
    for id, entry in all_graphs(drawn):
        combination = drawn[id]['combination']
        locks = [node for node in entry['graph']['nodes'] if node['type'] == 'lock']
        assert len(locks) == 1, id
        access = 'FAILABLE' if locks[0]['access_mode'] == 'FAILABLE' else 'REQUIRED_OR_OPTIONAL'
        assert (locks[0]['logic_gate'], locks[0]['open_mode'], access, locks[0]['lock_state']) == tuple(
            combination[dimension] for dimension in DIMENSIONS if dimension != 'key_usage'), id


def test_graphs_refer_only_to_their_own_nodes(drawn):
    for id, entry in all_graphs(drawn):
        ids = {node['id'] for node in entry['graph']['nodes']}
        for node in entry['graph']['nodes']:
            assert set(node.get('keys', [])) | set(node.get('locks', [])) <= ids, id


def test_graphs_leave_out_the_seed_graphs_entrance_and_goal(drawn):
    assert not any(node.get('role') for _, entry in all_graphs(drawn) for node in entry['graph']['nodes'])


def test_used_archetypes_are_the_ones_generated_graphs_contain(listed):
    generated = set()
    for seed in range(60):
        G = generate(seed, 25, environment_biomes=False, encounter_biomes=False)
        generated |= {data['archetype'] for _, data in G.nodes(data=True) if 'archetype' in data}
    assert {archetype['id'] for archetype in listed.values() if archetype['created_by']} == generated


def test_archetypes_are_grouped_by_the_shape_of_their_graph(drawn):
    special = {'sequence-lock': 'two-areas-secret', 'gambit-puzzle': 'two-areas', 'death-trap': 'two-areas',
               'tripwire-trap': 'one-area-returns'}
    assert {id: archetype['shape'] for id, archetype in drawn.items()} == {id: special.get(id, 'one-area') for id in drawn}


def test_an_archetype_lists_every_different_graph(drawn):
    described = {id: [(entry['productions'], entry['then'], entry['failable'], entry['shape']) for entry in archetype['graphs']]
                 for id, archetype in drawn.items()}
    assert described['sequence-lock'] == [
        (['P7a'], None, False, 'two-areas-secret'), (['P1a', 'P1c'], None, True, 'one-area'),
        (['P7a'], 'P9', False, 'two-areas-secret'), (['P1a', 'P1c'], 'P9', True, 'one-area-secret')]
    assert described['locked-chest'] == [(['P1a', 'P1c'], None, False, 'one-area'), (['P1a', 'P1c'], 'P8', False, 'one-area')]
    assert {id: len(graphs) for id, graphs in described.items()} == {
        'locked-chest': 2, 'sequence-lock': 4, 'gate-lock': 1, 'endless-tool': 2, 'pick-your-poison': 1, 'gambit-puzzle': 4,
        'tool-assist': 2, 'death-trap': 2, 'tripwire-trap': 1, 'ambush-at-the-gate': 2}


def test_created_by_names_the_productions_that_add_the_lock(listed):
    assert listed['sequence-lock']['created_by'] == [
        {'production': 'P7a', 'number': '7a', 'failable': False}, {'production': 'P1a', 'number': '1', 'failable': True},
        {'production': 'P1c', 'number': '1', 'failable': True}]


def test_a_locked_chest_needs_the_key_complexity_increase_adds(listed):
    one, more = ([node['key_type'] for node in entry['graph']['nodes'] if node['type'] == 'key']
                 for entry in listed['locked-chest']['graphs'])
    assert (one, more) == (['PRIMARY'], ['PRIMARY', 'PRIMARY'])
