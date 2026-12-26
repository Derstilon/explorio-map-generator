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
        assert [other['id'] for other in entry['differs_from']] == [other for other, _ in archetype.differs_from]


def test_the_longer_descriptions_reach_the_view(listed):
    for archetype in ARCHETYPES:
        entry = listed[archetype.id]
        assert (entry['details'], entry['mechanics'], entry['gate_cases'], entry['notes']) == (
            archetype.details, archetype.mechanics, list(archetype.gate_cases), list(archetype.notes))
        assert [(other['id'], other['text']) for other in entry['differs_from']] == list(archetype.differs_from)


def test_each_graph_shows_a_lock_with_the_archetypes_combination(drawn):
    for id, entry in all_graphs(drawn):
        combination = drawn[id]['combination']
        locks = [node for node in entry['graph']['nodes'] if node['type'] == 'lock' and not node.get('bypass')]
        assert len(locks) == 1, id
        access = 'FAILABLE' if locks[0]['access_mode'] == 'FAILABLE' else 'REQUIRED_OR_OPTIONAL'
        # a lock with a spent key stands open under the archetype it started with
        state = 'CLOSED' if entry['then'] == 'P13' else locks[0]['lock_state']
        assert (locks[0]['logic_gate'], locks[0]['open_mode'], access, state) == tuple(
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


def test_archetypes_are_grouped_by_the_number_of_areas(drawn):
    two = {'sequence-lock', 'gambit-puzzle', 'death-trap', 'quick-choice', 'cipher'}
    assert {id: archetype['shape'] for id, archetype in drawn.items()} == {
        id: 'two-areas' if id in two else 'one-area' for id in drawn}


def test_an_archetype_lists_every_different_graph_core_first(drawn):
    described = {id: [(entry['productions'], entry['then'], entry['left_out'], entry['shape']) for entry in archetype['graphs']]
                 for id, archetype in drawn.items()}
    assert described == {
        'locked-chest': [(['P1a', 'P1c'], None, [], 'one-area'), (['P1a', 'P1c'], 'P8', [], 'one-area'),
                         (['P1a', 'P1c'], 'P13', [], 'one-area'), (['P1a', 'P1c'], 'P15', [], 'one-area-bypass')],
        'gate-lock': [(['P2a', 'P2c'], None, [], 'one-area'), (['P2a', 'P2c'], 'P15', [], 'one-area-bypass')],
        'pick-your-poison': [(['P3a', 'P3c'], None, ['clue'], 'one-area'), (['P3a', 'P3c'], None, [], 'one-area'),
                             (['P3a', 'P3c'], 'P15', [], 'one-area-bypass')],
        'ambush-at-the-gate': [(['P4'], None, [], 'one-area'), (['P4'], 'P8', [], 'one-area'),
                               (['P4'], 'P15', [], 'one-area-bypass')],
        'tripwire-trap': [(['P5'], None, [], 'one-area-returns'),
                          (['P5'], 'P8', [], 'one-area-returns')],
        'tool-assist': [(['P6'], None, [], 'one-area'), (['P6'], 'P9', [], 'one-area-secret'),
                        (['P6'], 'P15', [], 'one-area-bypass')],
        'sequence-lock': [(['P7a'], None, ['bypass'], 'two-areas'), (['P7a'], None, [], 'two-areas-bypass'),
                          (['P7ao'], None, [], 'two-areas-returns'), (['P7a'], 'P9', [], 'two-areas-bypass-secret'),
                          (['P7ao'], 'P9', [], 'two-areas-returns-secret'),
                          (['P7ao'], 'P15', [], 'two-areas-bypass-returns')],
        'gambit-puzzle': [(['P7b'], None, [], 'two-areas'), (['P7b'], 'P9', [], 'two-areas-secret'),
                          (['P7b'], 'P15', [], 'two-areas-bypass')],
        'death-trap': [(['P7c'], None, ['clue'], 'two-areas-returns'),
                       (['P7c'], None, [], 'two-areas-returns'),
                       (['P7c'], 'P8', [], 'two-areas-returns'), (['P7c'], 'P9', [], 'two-areas-returns-secret'),
                       (['P7c'], 'P11', [], 'two-areas-returns'),
                       (['P7c'], 'P15', [], 'two-areas-bypass-returns')],
        'quick-choice': [(['P12a'], None, [], 'two-areas-returns'), (['P12a'], 'P9', [], 'two-areas-returns-secret'),
                         (['P12a'], 'P15', [], 'two-areas-bypass-returns')],
        'cipher': [(['P12b'], None, ['bypass', 'clue'], 'two-areas'), (['P12b'], None, [], 'two-areas-bypass'),
                   (['P12b'], 'P9', [], 'two-areas-bypass-secret')],
    }


def test_a_core_graph_has_no_additions_but_keeps_a_way_back(drawn):
    for id, archetype in drawn.items():
        core = archetype['graphs'][0]['graph']
        ways_back = {'returns'} if id in ('tripwire-trap', 'death-trap', 'quick-choice') else set()
        # sequence-lock's first core graph is the objective one, which has no way back
        assert {edge['mode'] for edge in core['edges']} == {'access', 'unlocks'} | ways_back, id
        assert not any(node.get('key_type') == 'CLUE' or node.get('bypass') for node in core['nodes']), id
        assert all(node['lock'] in {lock['id'] for lock in core['nodes'] if lock['type'] == 'lock'}
                   for node in core['nodes'] if node['type'] == 'key'), id


def test_created_by_names_the_productions_that_add_the_lock(listed):
    assert listed['locked-chest']['created_by'] == [{'production': 'P1a', 'number': '1'}, {'production': 'P1c', 'number': '1'}]


def test_a_locked_chest_needs_the_key_complexity_increase_adds(listed):
    one, more = ([node['key_type'] for node in entry['graph']['nodes'] if node['type'] == 'key']
                 for entry in listed['locked-chest']['graphs'] if entry['then'] in (None, 'P8'))
    assert (one, more) == (['PRIMARY'], ['PRIMARY', 'PRIMARY'])
