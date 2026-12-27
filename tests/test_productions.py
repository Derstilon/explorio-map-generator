from random import Random

import networkx as nx
import pytest

import archetypes
from lock_and_key_productions import PRODUCTION_LIST, PRODUCTIONS
from main import base_graph, generate
from nodes import AccessMode, KeyType, LockState, OpenMode, LogicGate, Reusability

CATALOGUE = archetypes.load()


def counts(G):
    types = [data['type'] for _, data in G.nodes(data=True)]
    return {kind: types.count(kind) for kind in ('access', 'lock', 'key')}


def access_parent(G, node):
    return [p for p in G.predecessors(node) if G.edges[p, node]['mode'] == 'access']


def access_children(G, node):
    return [s for s in G.successors(node) if G.edges[node, s]['mode'] == 'access']


def new_nodes(G, before):
    added = sorted(set(G.nodes) - before)
    return ([n for n in added if G.nodes[n]['type'] == 'lock'], [n for n in added if G.nodes[n]['type'] == 'key'],
            [n for n in added if G.nodes[n]['type'] == 'access'])


def graph_with_closed_lock():
    """Seed graph plus one chest, so A0 holds a closed lock (L1) and its key."""
    G = base_graph()
    assert PRODUCTIONS['P1a'].apply(G, Random(0))
    return G


# production -> (archetype id of the new lock, number of new areas, number of new keys)
EXPECTED = {
    'P1a': ('locked-chest', 1, 1), 'P1b': ('locked-chest', 1, 1), 'P1c': ('locked-chest', 1, 1),
    'P2a': ('gate-lock', 1, 2), 'P2b': ('gate-lock', 1, 2), 'P2c': ('gate-lock', 1, 2),
    'P3a': ('pick-your-poison', 1, 3), 'P3b': ('pick-your-poison', 1, 3), 'P3c': ('pick-your-poison', 1, 3),
    'P4': ('ambush-at-the-gate', 1, 1), 'P5': ('tripwire-trap', 1, 1), 'P6': ('tool-assist', 1, 2),
    'P7ao': ('sequence-lock', 2, 2), 'P7b': ('gambit-puzzle', 2, 2), 'P7c': ('death-trap', 2, 2), 'P12a': ('quick-choice', 2, 2),
}


@pytest.mark.parametrize('name', sorted(EXPECTED))
def test_each_lock_production_adds_its_archetype(name):
    archetype_id, areas, keys = EXPECTED[name]
    G = graph_with_closed_lock()
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(1))
    locks, new_keys, new_areas = new_nodes(G, before)
    assert (len(locks), len(new_areas), len(new_keys)) == (1, areas, keys)
    lock = locks[0]
    archetypes.tag_locks(CATALOGUE, G)
    assert G.nodes[lock]['archetype'] == archetype_id
    assert PRODUCTIONS[name].number in CATALOGUE.by_id[archetype_id].productions
    assert G.nodes[lock]['keys'] == set(new_keys)
    assert sorted(access_children(G, lock)) == new_areas


def test_variant_b_moves_the_matched_lock_behind_the_new_lock():
    G = graph_with_closed_lock()
    before = set(G.nodes)
    assert PRODUCTIONS['P2b'].apply(G, Random(0))
    _, _, [behind] = new_nodes(G, before)
    assert access_parent(G, 'L1') == [behind]
    assert 'L1' not in G.nodes['A0']['locks'] and 'L1' in G.nodes[behind]['locks']
    assert all(G.nodes[n]['depth'] == G.nodes[behind]['depth'] + 1 for n in access_children(G, 'L1'))


def test_variant_c_moves_the_matched_key_behind_the_new_lock():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P3c'].apply(G, Random(0))
    _, keys, [behind] = new_nodes(G, before)
    assert access_parent(G, 'K0') == [behind]
    assert all(access_parent(G, key) == ['A0'] for key in keys), 'the decision keys stay in front of the lock'


def test_variant_b_needs_a_closed_lock_in_an_area():
    G = base_graph()  # only L0, which no area opens to
    assert PRODUCTIONS['P1b'].apply(G, Random(0)) is False
    assert counts(G) == {'access': 1, 'lock': 1, 'key': 1}


def test_gate_has_a_reusable_key_on_each_side():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P2a'].apply(G, Random(0))
    _, keys, [behind] = new_nodes(G, before)
    assert sorted(access_parent(G, key)[0] for key in keys) == ['A0', behind]
    assert all(G.nodes[key]['reusability'] == Reusability.REUSABLE for key in keys)


def test_ambush_key_lies_in_the_ambush_area():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P4'].apply(G, Random(0))
    [lock], [key], [behind] = new_nodes(G, before)
    assert access_parent(G, key) == [behind]
    assert G.nodes[behind]['access_mode'] == AccessMode.OPTIONAL and G.nodes[lock]['lock_state'] == LockState.OPEN


def test_tripwire_area_returns_to_the_area_before_it():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P5'].apply(G, Random(0))
    _, keys, [behind] = new_nodes(G, before)
    assert G.edges[behind, 'A0']['mode'] == 'returns'
    assert {G.nodes[key]['access_mode'] for key in keys} == {AccessMode.OPTIONAL}
    assert G.nodes[behind]['access_mode'] == AccessMode.FAILABLE


@pytest.mark.parametrize('name', sorted(EXPECTED))
def test_trap_keys_of_each_production(name):
    G = graph_with_closed_lock()
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(1))
    _, keys, _ = new_nodes(G, before)
    primary = [G.nodes[key].get('trap', False) for key in keys if G.nodes[key]['key_type'] == KeyType.PRIMARY]
    if name in ('P5', 'P7c'):
        assert primary == [True], 'a NOR lock: no input may be active'
    elif name in ('P7ao', 'P12a'):
        assert sorted(primary) == [False, True]
    else:
        assert not any(G.nodes[key].get('trap') for key in keys)


@pytest.mark.parametrize('name', ['P5', 'P7c'])
def test_a_trap_key_needs_another_key_in_its_area(name):
    G = base_graph()
    G.remove_node('K0')
    G.nodes['A0']['keys'] = set()
    assert PRODUCTIONS[name].apply(G, Random(0)) is False


@pytest.mark.parametrize('seed', range(60))
def test_no_area_outside_a_trapped_chest_holds_only_trap_keys(seed):
    G = generate(seed, 25, environment_biomes=False, encounter_biomes=False)
    for area, data in G.nodes(data=True):
        if data['type'] == 'access' and not data.get('bait'):
            traps = [bool(G.nodes[key].get('trap')) for key in data['keys'] if G.nodes[key]['key_type'] != KeyType.CLUE]
            assert not traps or not all(traps), area


@pytest.mark.parametrize('name, traps', [('P5', 3), ('P7c', 2)])
def test_complexity_increase_duplicates_the_trap_key_of_a_nor_lock(name, traps):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    while PRODUCTIONS['P8'].apply(G, Random(0)):
        pass
    keys = [G.nodes[key] for key in G.nodes['L1']['keys'] if G.nodes[key]['key_type'] == KeyType.PRIMARY]
    assert len(keys) == traps
    assert len({(key['reusability'], key['access_mode'], key['trap']) for key in keys}) == 1


@pytest.mark.parametrize('access, real', [(AccessMode.REQUIRED, 2), (AccessMode.OPTIONAL, 1), (AccessMode.FAILABLE, 1)])
def test_a_decision_offers_two_real_keys_in_required_content(access, real):
    G = base_graph()
    G.nodes['A0']['access_mode'] = access
    before = set(G.nodes)
    assert PRODUCTIONS['P3a'].apply(G, Random(0))
    _, keys, _ = new_nodes(G, before)
    assert sum(G.nodes[key]['key_type'] == KeyType.PRIMARY for key in keys) == real


def test_a_passage_into_a_fail_area_is_rare():
    applied = 0
    for seed in range(400):
        G = base_graph()
        assert PRODUCTIONS['P7a'].apply(G, Random(0))
        applied += PRODUCTIONS['P9b'].apply(G, Random(seed))
    assert 20 <= applied <= 60, 'about one in ten'


def ways_out(G, area):
    return [(target, mode) for _, target, mode in G.out_edges(area, data='mode') if mode in ('returns', 'secret')]


@pytest.mark.parametrize('name', ['P1b', 'P2b', 'P3b'])
def test_a_death_trap_lock_stays_with_its_trap_key(name):
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0))
    assert PRODUCTIONS[name].apply(G, Random(0)) is False
    assert PRODUCTIONS['P7a'].apply(G, Random(0))
    assert PRODUCTIONS[name].apply(G, Random(0)), 'a sequence lock opens its fail area for good, so it may move'


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d'])
def test_the_only_way_out_of_a_fail_area_never_moves_behind_a_lock(name):
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0))
    assert PRODUCTIONS['P9b'].apply(G, Random(0), allow_rare=True)
    assert PRODUCTIONS[name].apply(G, Random(0)) is False


@pytest.mark.parametrize('seed', range(60))
def test_a_death_trap_keeps_its_trap_keys_lock_and_way_out_in_one_area(seed, monkeypatch):
    monkeypatch.setattr('lock_and_key_productions.rules.RARE_CHANCE', 0.8)
    G = generate(seed, 30, environment_biomes=False, encounter_biomes=False)
    for fail in [node for node, data in G.nodes(data=True) if data.get('outcome') == 'fail']:
        [lock] = access_parent(G, fail)
        if G.nodes[lock]['logic_gate'] != LogicGate.NOR:  # only a death trap forces the player in
            continue
        traps = {access_parent(G, key)[0] for key in G.nodes[lock]['keys'] if G.nodes[key].get('trap')}
        [(target, _)] = ways_out(G, fail)
        assert traps == {target} == set(access_parent(G, lock))


def test_a_passage_replaces_the_way_back_from_a_fail_area():
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0))
    [fail] = [node for node, data in G.nodes(data=True) if data.get('outcome') == 'fail']
    assert PRODUCTIONS['P9b'].apply(G, Random(0), allow_rare=False) is False
    assert PRODUCTIONS['P9b'].apply(G, Random(0), allow_rare=True)
    assert G.edges[fail, 'A0']['mode'] == 'secret' and G.edges['A0', fail]['mode'] == 'secret'
    assert PRODUCTIONS['P9b'].apply(G, Random(0), allow_rare=True) is False


def test_a_trap_key_is_never_moved_away_from_its_lock():
    for seed in range(20):
        G = base_graph()
        assert PRODUCTIONS['P5'].apply(G, Random(0))
        [trap] = [key for key, data in G.nodes(data=True) if data.get('trap')]
        assert PRODUCTIONS['P1c'].apply(G, Random(seed))
        assert access_parent(G, trap) == ['A0']


@pytest.mark.parametrize('name', [name for name in sorted(EXPECTED) if PRODUCTIONS[name].number in ('1', '2', '3')])
def test_an_ordinary_lock_in_failable_content_keeps_its_archetype(name):
    G = graph_with_closed_lock()
    for node in ('A0', 'A1', 'K0', 'K1'):
        G.nodes[node]['access_mode'] = AccessMode.FAILABLE
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(1))
    [lock], keys, [behind] = new_nodes(G, before)
    archetypes.tag_locks(CATALOGUE, G)
    assert G.nodes[lock]['archetype'] == EXPECTED[name][0]
    assert {G.nodes[node]['access_mode'] for node in (*keys, behind)} == {AccessMode.FAILABLE}, 'the content can still be lost'


def test_a_failable_lock_does_not_make_the_area_before_it_failable():
    G = base_graph()
    assert PRODUCTIONS['P6'].apply(G, Random(0))
    before = set(G.nodes)
    assert PRODUCTIONS['P1b'].apply(G, Random(0))
    [lock], _, [behind] = new_nodes(G, before)
    assert access_parent(G, 'L1') == [behind]
    assert G.nodes[lock]['access_mode'] == G.nodes[behind]['access_mode'] == AccessMode.REQUIRED


def test_a_key_added_to_a_chest_in_failable_content_can_be_lost_too():
    G = base_graph()
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE
    assert PRODUCTIONS['P1a'].apply(G, Random(0)) and PRODUCTIONS['P8'].apply(G, Random(0))
    assert G.nodes['K2']['access_mode'] == AccessMode.FAILABLE


@pytest.mark.parametrize('name, outcomes', [('P7a', ['fail', 'success']), ('P7ao', ['fail', 'success']), ('P7b', ['choice', 'choice']),
                                            ('P7c', ['fail', 'success'])])
def test_multiple_area_locks_mark_each_outcome(name, outcomes):
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(0))
    _, _, areas = new_nodes(G, before)
    assert sorted(G.nodes[area]['outcome'] for area in areas) == outcomes


def test_death_trap_has_a_way_back_from_both_its_areas():
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0))
    returns = {(G.nodes[u].get('outcome'), v) for u, v, mode in G.edges(data='mode') if mode == 'returns'}
    assert returns == {('fail', 'A0'), ('success', 'A0')}
    assert PRODUCTIONS['P9'].apply(G, Random(0), allow_rare=True) is False, 'the way back already lets the player out'


@pytest.mark.parametrize('name', ['P4', 'P5', 'P6', 'P7a', 'P7ao', 'P7b', 'P7c'])
def test_trap_productions_need_an_area_that_is_not_failable(name):
    G = base_graph()
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE
    assert PRODUCTIONS[name].apply(G, Random(0)) is False


def test_complexity_increase_adds_a_primary_key_to_a_closed_and_lock():
    G = graph_with_closed_lock()
    assert PRODUCTIONS['P8'].apply(G, Random(0))
    assert len(G.nodes['L1']['keys']) == 2
    assert {G.nodes[key]['key_type'] for key in G.nodes['L1']['keys']} == {KeyType.PRIMARY}


def test_complexity_increase_adds_a_clue_to_other_locks_and_stops_at_3_keys():
    G = base_graph()
    assert PRODUCTIONS['P4'].apply(G, Random(0))  # an open XOR lock
    for _ in range(2):
        assert PRODUCTIONS['P8'].apply(G, Random(0))
    assert {G.nodes[key]['key_type'] for key in G.nodes['L1']['keys']} == {KeyType.PRIMARY, KeyType.CLUE}
    assert len(G.nodes['L1']['keys']) == 3
    assert PRODUCTIONS['P8'].apply(G, Random(0)) is False


def test_complexity_increase_skips_or_failable_and_the_entrance():
    G = base_graph()
    assert PRODUCTIONS['P8'].apply(G, Random(0)) is False  # L0 is the entrance
    assert PRODUCTIONS['P2a'].apply(G, Random(0))  # OR
    assert PRODUCTIONS['P8'].apply(G, Random(0)) is False
    assert PRODUCTIONS['P7a'].apply(G, Random(0))  # failable, with an ordinary key
    assert PRODUCTIONS['P8'].apply(G, Random(0)) is False


def test_failure_decrease_adds_one_secret_passage_around_a_failable_lock():
    G = base_graph()
    assert PRODUCTIONS['P9'].apply(G, Random(0)) is False
    before = set(G.nodes)
    assert PRODUCTIONS['P6'].apply(G, Random(0))
    _, _, [behind] = new_nodes(G, before)
    assert PRODUCTIONS['P9'].apply(G, Random(0))
    assert G.edges['A0', behind]['mode'] == 'secret' and G.edges[behind, 'A0']['mode'] == 'secret'
    assert PRODUCTIONS['P9'].apply(G, Random(0)) is False, 'one passage per failable lock'


def test_every_production_has_a_role_and_a_description():
    assert [production.name for production in PRODUCTION_LIST] == list(PRODUCTIONS)
    assert {production.role for production in PRODUCTION_LIST} == {'spread', 'filler', 'objective', 'meta'}
    assert all(production.description for production in PRODUCTION_LIST)


@pytest.mark.parametrize('seed', range(5))
def test_every_key_unlocks_exactly_one_lock_and_is_reachable(seed):
    G = base_graph()
    rng = Random(seed)
    for _ in range(25):
        rng.choice(PRODUCTION_LIST).apply(G, rng)
    for node, data in G.nodes(data=True):
        if data['type'] == 'key':
            assert [s for s in G.successors(node) if G.edges[node, s]['mode'] == 'unlocks'] == [data['lock']]
            assert len(access_parent(G, node)) == 1
        if data['type'] == 'access':
            assert isinstance(data['depth'], int)
            assert isinstance(data['access_mode'], AccessMode)


def test_objective_moves_the_goal_into_its_success_area_which_the_fail_area_leads_to_too():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P7a'].apply(G, Random(0))
    locks, _, areas = new_nodes(G, before)
    [success] = [area for area in areas if G.nodes[area]['outcome'] == 'success']
    [fail] = [area for area in areas if G.nodes[area]['outcome'] == 'fail']
    [bypass] = [lock for lock in locks if G.nodes[lock].get('bypass')]
    assert access_parent(G, 'K0') == [success]
    assert access_parent(G, bypass) == [fail] and access_children(G, bypass) == [success]
    keys = {access_parent(G, key)[0]: G.nodes[key].get('secret', False) for key in G.nodes[bypass]['keys']}
    assert keys == {fail: False, success: True}
    assert (G.nodes[bypass]['lock_state'], G.nodes[bypass]['open_mode']) == (LockState.CLOSED, OpenMode.BISTABLE)
    assert {G.nodes[key]['reusability'] for key in G.nodes[bypass]['keys']} == {Reusability.REUSABLE}
    [main] = [lock for lock in locks if lock != bypass]
    assert {G.nodes[key]['access_mode'] for key in G.nodes[main]['keys']} == {AccessMode.FAILABLE}
    assert G.nodes[fail]['costly']
    assert G.nodes[success]['access_mode'] != AccessMode.FAILABLE, 'failing the lock never loses the goal'
    assert secret_edges(G) == [], 'no passage from the start'
    archetypes.tag_locks(CATALOGUE, G)
    assert 'archetype' not in G.nodes[bypass]


def test_an_optional_sequence_lock_has_one_way_backs_and_no_way_from_fail_to_success():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P7ao'].apply(G, Random(0))
    [lock], keys, areas = new_nodes(G, before)
    fail, success = (next(a for a in areas if G.nodes[a]['outcome'] == outcome) for outcome in ('fail', 'success'))
    returns = {(u, v) for u, v, mode in G.edges(data='mode') if mode == 'returns'}
    assert returns == {(success, 'A0'), (fail, 'A0')}
    assert {G.nodes[key]['access_mode'] for key in keys} == {AccessMode.OPTIONAL}
    assert G.nodes[success]['access_mode'] == AccessMode.FAILABLE
    assert access_children(G, fail) == []


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d'])
@pytest.mark.parametrize('steps', [('P6', 'P9c'), ('P7c', 'P9b')])
def test_a_passage_that_replaced_a_way_back_never_moves(steps, name):
    G = base_graph()
    for step in steps:
        assert PRODUCTIONS[step].apply(G, Random(0), allow_rare=True)
    before = secret_edges(G)
    PRODUCTIONS[name].apply(G, Random(0), allow_rare=True)
    assert secret_edges(G) == before


def test_a_failable_lock_with_a_passage_keeps_its_far_side_tool():
    G = base_graph()
    assert PRODUCTIONS['P6'].apply(G, Random(0)) and PRODUCTIONS['P9'].apply(G, Random(0))
    assert PRODUCTIONS['P2d'].apply(G, Random(0)), 'the passage now comes from the new area'
    assert PRODUCTIONS['P9c'].apply(G, Random(0)) is False, 'one passage per failable lock'


def test_tool_assist_leaves_the_spare_on_the_far_side():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P6'].apply(G, Random(0))
    _, keys, [behind] = new_nodes(G, before)
    assert {G.nodes[key]['key_type']: access_parent(G, key)[0] for key in keys} == {
        KeyType.PRIMARY: 'A0', KeyType.SPARE: behind}


def test_a_secret_passage_replaces_the_far_side_tool():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P6'].apply(G, Random(0))
    [lock], _, [behind] = new_nodes(G, before)
    assert PRODUCTIONS['P9c'].apply(G, Random(0))
    assert [G.nodes[key]['key_type'] for key in G.nodes[lock]['keys']] == [KeyType.PRIMARY]
    assert G.nodes[behind]['keys'] == set()
    assert G.edges[behind, 'A0']['mode'] == 'secret'
    assert G.edges['A0', behind]['found_from'] == behind and G.edges['A0', behind]['permanent']
    assert PRODUCTIONS['P9c'].apply(G, Random(0)) is False
    archetypes.tag_locks(CATALOGUE, G)
    assert G.nodes[lock]['archetype'] == 'tool-assist'


@pytest.mark.parametrize('name, permanent', [('P5', False), ('P7ao', False), ('P7c', True)])
def test_a_way_back_is_permanent_where_the_lock_can_shut_again(name, permanent):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    assert {bool(data.get('permanent')) for _, _, data in G.edges(data=True) if data['mode'] == 'returns'} == {permanent}


def test_objective_needs_the_goal_and_an_area_that_is_not_failable():
    G = base_graph()
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE
    assert PRODUCTIONS['P7a'].apply(G, Random(0)) is False
    G = base_graph()
    assert PRODUCTIONS['P7a'].apply(G, Random(0))
    assert PRODUCTIONS['P7a'].apply(G, Random(0)), 'it applies again in the area the goal moved to'
    assert PRODUCTIONS['P1a'].apply(G, Random(0))
    G.remove_node('K0')
    assert PRODUCTIONS['P7a'].apply(G, Random(0)) is False, 'no goal, nothing to hide'


def test_only_objective_productions_have_the_objective_role():
    assert [production.name for production in PRODUCTION_LIST if production.role == 'objective'] == ['P7a', 'P12a', 'P12b']


def test_goal_leaves_the_first_area_when_an_objective_step_runs():
    from main import generate
    G = generate(42, 2, weights={'P7a': 1})
    assert any(data['created_by'] == 'P7a' for _, data in G.nodes(data=True))
    assert access_parent(G, 'K0') != ['A0']


def secret_edges(G):
    return sorted((u, v) for u, v, data in G.edges(data=True) if data['mode'] == 'secret')


def graph_with_passage():
    """A Tool assist on the seed graph with a passage from A0 to the area behind it."""
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P6'].apply(G, Random(0))
    _, _, [behind] = new_nodes(G, before)
    assert PRODUCTIONS['P9'].apply(G, Random(0))
    return G, behind


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d'])
def test_variant_d_moves_the_passage_entrance_behind_the_new_lock(name):
    G, success = graph_with_passage()
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(0))
    [lock], _, areas = new_nodes(G, before)
    [entrance] = [u for u, v in secret_edges(G) if v == success]
    assert entrance in areas and access_parent(G, entrance) == [lock]
    assert secret_edges(G) == sorted([(entrance, success), (success, entrance)])
    assert G.edges[entrance, success]['entrance'] and not G.edges[success, entrance]['entrance']
    assert G.nodes[entrance]['access_mode'] != AccessMode.FAILABLE


def test_variant_d_needs_a_passage_entrance_in_the_area():
    G = base_graph()
    assert PRODUCTIONS['P2d'].apply(G, Random(0)) is False


def test_variant_d_does_not_take_a_passage_by_its_far_end():
    G, behind = graph_with_passage()
    # only the far end is in an area variant d accepts
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE
    G.nodes[behind]['access_mode'] = AccessMode.OPTIONAL
    assert PRODUCTIONS['P2d'].apply(G, Random(0)) is False


def test_a_secret_way_in_also_takes_a_passage_from_a_failable_area():
    G, _ = graph_with_passage()
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE  # variant d would not take it, but P10 moves nothing deeper
    assert PRODUCTIONS['P10'].apply(G, Random(0))


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d'])
def test_a_passage_never_moves_into_a_failable_area(name):
    G, _ = graph_with_passage()
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE  # the new area would inherit FAILABLE
    assert PRODUCTIONS[name].apply(G, Random(0)) is False


def passage_entrances(G):
    return {(u, v) for u, v in secret_edges(G) if G.edges[u, v]['entrance']}


@pytest.mark.parametrize('name', sorted(PRODUCTIONS))
def test_no_production_moves_a_passage_into_failable_content(name):
    for seed in range(20):
        G, _ = graph_with_passage()
        before = passage_entrances(G)
        PRODUCTIONS[name].apply(G, Random(seed), allow_rare=True)
        for area, _ in passage_entrances(G) - before:
            assert G.nodes[area]['access_mode'] != AccessMode.FAILABLE
            assert all(G.nodes[lock]['access_mode'] != AccessMode.FAILABLE
                       for lock in G.predecessors(area) if G.nodes[lock]['type'] == 'lock')


def test_failure_decrease_does_not_add_a_passage_again_after_its_entrance_moved():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P6'].apply(G, Random(0))
    _, _, [behind] = new_nodes(G, before)
    assert PRODUCTIONS['P9'].apply(G, Random(0))
    assert PRODUCTIONS['P2d'].apply(G, Random(0))
    assert ('A0', behind) not in G.edges
    assert PRODUCTIONS['P9'].apply(G, Random(0)) is False


def leads_out(G, area, other):
    data = G.edges[area, other]
    return data['mode'] == 'returns' or data['mode'] == 'secret' and data['found_from'] == area


def can_be_retried(G, lock):
    """A stable lock whose inputs are never used up, or that has a refill for each input, and whose fail area leads out.
    A bistable lock keeps what a failure did, so it is never retried."""
    keys = [G.nodes[key] for key in G.nodes[lock]['keys']]
    inputs = [key for key in keys if key['key_type'] != KeyType.SPARE]
    refills = [key for key in keys if key['key_type'] == KeyType.SPARE and key['reusability'] == Reusability.CONSUMABLE]
    return (G.nodes[lock]['open_mode'] == OpenMode.STABLE
            and (all(key['reusability'] == Reusability.REUSABLE for key in inputs) or len(refills) >= len(inputs))
            and any(G.nodes[area].get('outcome') == 'fail' and any(leads_out(G, area, s) for s in G.successors(area))
                    for area in access_children(G, lock)))


def reachable_keys_when_every_failable_lock_fails(G):
    """Keys the player can reach when every FAILABLE lock is failed or left shut.

    A failed lock opens its fail area, never another one, unless it can be retried: its keys are never used up and the
    fail area returns. Any other lock opens once it is open by default or one of its
    keys is reachable; areas also connect through `returns` edges. A secret passage is used only from the area
    it is found in.
    """
    [start] = [node for node, data in G.nodes(data=True) if data.get('role') == 'start']
    opened, areas, keys = {start}, set(), set()
    while True:
        size = len(opened) + len(areas) + len(keys)
        areas |= {child for lock in opened for child in access_children(G, lock)}
        areas |= {child for area in list(areas) for lock in G.nodes[area]['locks']
                  if any(G.nodes[key].get('trap') and key in keys for key in G.nodes[lock]['keys'])
                  for child in access_children(G, lock) if G.nodes[child].get('outcome') == 'fail'}
        areas |= {s for area in list(areas) for s in G.successors(area) if leads_out(G, area, s)}
        keys |= {s for area in areas for s in access_children(G, area) if G.nodes[s]['type'] == 'key'}
        opened |= {lock for area in areas for lock in access_children(G, area)
                   if G.nodes[lock]['type'] == 'lock'
                   and (G.nodes[lock]['access_mode'] != AccessMode.FAILABLE or can_be_retried(G, lock))
                   and (G.nodes[lock]['lock_state'] == LockState.OPEN or G.nodes[lock]['keys'] & keys)}
        if len(opened) + len(areas) + len(keys) == size:
            return keys


@pytest.mark.parametrize('seed', range(100))
def test_failing_every_failable_lock_never_loses_the_goal(seed):
    G = generate(seed, 25, environment_biomes=False, encounter_biomes=False)
    [goal] = [node for node, data in G.nodes(data=True) if data.get('role') == 'goal']
    assert goal in reachable_keys_when_every_failable_lock_fails(G)


def graph_with_tripwire():
    G = base_graph()
    assert PRODUCTIONS['P5'].apply(G, Random(0))
    [trigger] = [key for key, data in G.nodes(data=True) if data.get('trap')]
    return G, trigger


def test_a_trapped_chest_holds_the_trigger_and_comes_with_a_clue():
    G, trigger = graph_with_tripwire()
    before = set(G.nodes)
    assert PRODUCTIONS['P1m'].apply(G, Random(0))
    [chest], keys, [inside] = new_nodes(G, before)
    assert G.nodes[chest]['trapped'] and G.nodes[inside]['bait']
    assert access_parent(G, trigger) == [inside] and G.nodes[trigger]['lock'] == 'L1', 'it still fires the tripwire'
    assert sorted(G.nodes[key]['key_type'].name for key in keys) == ['CLUE', 'PRIMARY']
    assert all(access_parent(G, key) == ['A0'] for key in keys)
    archetypes.tag_locks(CATALOGUE, G)
    assert G.nodes[chest]['archetype'] == 'locked-chest'


@pytest.mark.parametrize('seed', range(20))
def test_a_trapped_chests_clue_is_never_moved_away(seed):
    G, _ = graph_with_tripwire()
    assert PRODUCTIONS['P1m'].apply(G, Random(0))
    [clue] = [node for node, data in G.nodes(data=True) if data.get('anchored')]
    for name in ('P1c', 'P2c', 'P3c'):
        PRODUCTIONS[name].apply(G, Random(seed))
    assert access_parent(G, clue) == ['A0']
    assert all(G.nodes[key]['access_mode'] == AccessMode.OPTIONAL for key in G.nodes[G.nodes[clue]['lock']]['keys'])


@pytest.mark.parametrize('name', sorted(PRODUCTIONS))
def test_nothing_is_built_inside_a_trapped_chest(name):
    G, _ = graph_with_tripwire()
    before = set(G.nodes)
    assert PRODUCTIONS['P1m'].apply(G, Random(0))
    _, _, [inside] = new_nodes(G, before)
    for seed in range(10):
        applied = G.copy()
        for data in (applied.nodes[node] for node in applied):
            for field in ('keys', 'locks'):
                if field in data:
                    data[field] = set(data[field])
        if PRODUCTIONS[name].apply(applied, Random(seed), allow_rare=True):
            assert len(applied.nodes[inside]['keys']) == 1 and not applied.nodes[inside]['locks']


def test_a_trapped_chest_takes_only_a_tripwire_trigger():
    for name in ('P7a', 'P7c'):
        G = base_graph()
        assert PRODUCTIONS[name].apply(G, Random(0))
        assert PRODUCTIONS['P1m'].apply(G, Random(0)) is False, name


def test_a_trapped_chest_gets_no_more_keys():
    G, _ = graph_with_tripwire()
    assert PRODUCTIONS['P1m'].apply(G, Random(0))
    keys = set(G.nodes['L2']['keys'])
    while PRODUCTIONS['P8'].apply(G, Random(0)):
        pass
    assert G.nodes['L2']['keys'] == keys


# the seed graph's area is required, so a Decision there offers two keys
@pytest.mark.parametrize('name, guarded', [('P3a', 2), ('P4', 1), ('P4d', 1)])
def test_consumable_keys_of_a_decision_and_an_ambush_are_guarded(name, guarded):
    G = graph_with_passage()[0] if name == 'P4d' else base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(0))
    keys = [G.nodes[key] for key in set(G.nodes) - before if G.nodes[key].get('guarded')]
    assert len(keys) == guarded and all(key['reusability'] == Reusability.CONSUMABLE for key in keys)


@pytest.mark.parametrize('name', ['P7a', 'P12b'])
def test_the_long_way_from_a_fail_area_has_a_guarded_lock_and_key(name):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    [lock, key] = sorted((node for node, data in G.nodes(data=True) if data.get('guarded')),
                         key=lambda node: G.nodes[node]['type'] != 'lock')
    assert G.nodes[lock].get('bypass') and G.nodes[key]['lock'] == lock
    [area] = access_parent(G, key)
    assert G.nodes[area]['outcome'] == 'fail'


@pytest.mark.parametrize('name', ['P1c', 'P2c', 'P3c'])
def test_a_guarded_key_is_never_locked_away(name):
    G = base_graph()
    assert PRODUCTIONS['P4'].apply(G, Random(0))
    [guarded] = [key for key, data in G.nodes(data=True) if data.get('guarded')]
    area = access_parent(G, guarded)
    for seed in range(20):
        H = G.copy()
        assert PRODUCTIONS[name].apply(H, Random(seed))
        assert access_parent(H, guarded) == area


def test_a_quick_choice_can_be_retried_and_keeps_its_two_keys_together():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P12a'].apply(G, Random(0))
    [lock], keys, areas = new_nodes(G, before)
    fail, success = (next(a for a in areas if G.nodes[a]['outcome'] == outcome) for outcome in ('fail', 'success'))
    assert access_parent(G, 'K0') == [success] and G.nodes[success]['access_mode'] == AccessMode.REQUIRED
    assert {(u, v) for u, v, mode in G.edges(data='mode') if mode == 'returns'} == {(fail, 'A0'), (success, 'A0')}
    assert all(G.nodes[key]['reusability'] == Reusability.REUSABLE for key in keys)
    assert PRODUCTIONS['P1b'].apply(G, Random(0)) is False
    for seed in range(20):
        applied = base_graph()
        assert PRODUCTIONS['P12a'].apply(applied, Random(0)) and PRODUCTIONS['P1c'].apply(applied, Random(seed))
        assert all(access_parent(applied, key) == ['A0'] for key in keys)


def test_a_cipher_leads_to_the_goal_from_either_side():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P12b'].apply(G, Random(0))
    locks, _, areas = new_nodes(G, before)
    fail, success = (next(a for a in areas if G.nodes[a]['outcome'] == outcome) for outcome in ('fail', 'success'))
    [bypass] = [lock for lock in locks if G.nodes[lock].get('bypass')]
    assert access_parent(G, bypass) == [fail] and access_children(G, bypass) == [success]
    assert G.nodes[fail]['costly']
    assert access_parent(G, 'K0') == [success] and G.nodes[success]['access_mode'] == AccessMode.REQUIRED
    archetypes.tag_locks(CATALOGUE, G)
    assert [G.nodes[lock].get('archetype') for lock in locks] == ['cipher', None]


@pytest.mark.parametrize('seed', range(20))
def test_a_ciphers_clue_stays_in_front_of_it(seed):
    G = base_graph()
    assert PRODUCTIONS['P12b'].apply(G, Random(0))
    [clue] = [key for key, data in G.nodes(data=True) if data.get('key_type') == KeyType.CLUE]
    PRODUCTIONS['P1c'].apply(G, Random(seed))
    assert access_parent(G, clue) == ['A0'] and G.nodes[clue]['lock'] == 'L1'


def test_a_secret_lock_stays_open_and_its_keys_are_never_used_up():
    G, _ = graph_with_passage()
    assert PRODUCTIONS['P10'].apply(G, Random(0))
    [lock] = [node for node, data in G.nodes(data=True) if data.get('bypass')]
    assert G.nodes[lock]['open_mode'] == OpenMode.BISTABLE
    assert {G.nodes[key]['reusability'] for key in G.nodes[lock]['keys']} == {Reusability.REUSABLE}


@pytest.mark.parametrize('seed', range(20))
def test_a_disarm_key_is_a_reusable_spare_in_the_fail_area(seed):
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0)) and PRODUCTIONS['P11'].apply(G, Random(seed))
    [key] = [node for node, data in G.nodes(data=True) if data.get('disarms')]
    assert G.nodes[access_parent(G, key)[0]]['outcome'] == 'fail'
    assert (G.nodes[key]['key_type'], G.nodes[key]['reusability']) == (KeyType.SPARE, Reusability.REUSABLE)


def test_a_disarm_key_leaves_room_for_another_trap():
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0)) and PRODUCTIONS['P11'].apply(G, Random(0))
    assert PRODUCTIONS['P8'].apply(G, Random(0))


def test_the_lock_a_secret_way_in_skips_stays_beside_it():
    G, behind = graph_with_passage()
    assert PRODUCTIONS['P10'].apply(G, Random(0))
    [lock] = [node for node in G.predecessors(behind) if not G.nodes[node].get('bypass')]
    for name in ('P1b', 'P2b', 'P3b'):
        for seed in range(20):
            PRODUCTIONS[name].apply(G, Random(seed))
    assert G.has_edge('A0', lock)


def test_a_secret_way_in_needs_the_lock_it_skips_in_the_passages_area():
    G, _ = graph_with_passage()
    assert PRODUCTIONS['P1b'].apply(G, Random(0)), 'the tool assist moves behind a chest, the passage stays'
    assert PRODUCTIONS['P10'].apply(G, Random(0)) is False


def test_a_secret_way_in_replaces_a_passage_with_a_lock():
    G, behind = graph_with_passage()
    before = set(G.nodes)
    assert PRODUCTIONS['P10'].apply(G, Random(0))
    [lock], keys, _ = new_nodes(G, before)
    assert secret_edges(G) == [] and G.nodes[lock]['bypass']
    assert access_parent(G, lock) == ['A0'] and access_children(G, lock) == [behind]
    assert {access_parent(G, key)[0]: G.nodes[key].get('secret', False) for key in keys} == {'A0': True, behind: False}
    assert PRODUCTIONS['P9'].apply(G, Random(0)) is False, 'no passage beside the secret lock'


def test_a_death_trap_is_disarmed_from_its_fail_area_once():
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0))
    before = set(G.nodes)
    assert PRODUCTIONS['P11'].apply(G, Random(0))
    _, [key], _ = new_nodes(G, before)
    [fail] = [area for area, data in G.nodes(data=True) if data.get('outcome') == 'fail']
    assert access_parent(G, key) == [fail] and G.nodes[key]['disarms']
    assert PRODUCTIONS['P11'].apply(G, Random(0)) is False
    archetypes.tag_locks(CATALOGUE, G)
    assert G.nodes['L1']['archetype'] == 'death-trap'


def generated(seed, steps=25, **weights):
    return generate(seed, steps, weights={**{name: 1 for name in PRODUCTIONS}, **weights},
                    environment_biomes=False, encounter_biomes=False)


def access_graph(G):
    return G.edge_subgraph([(u, v) for u, v, mode in G.edges(data='mode') if mode == 'access'])


def main_locks(G):
    return [node for node, data in G.nodes(data=True) if data['type'] == 'lock' and not data.get('bypass')]


def test_every_area_behind_a_branching_lock_leads_back_and_one_door_is_negated():
    branching = 0
    for seed in range(60):
        G = generated(seed)
        for lock in main_locks(G):
            behind = [area for area in access_children(G, lock) if G.nodes[area]['type'] == 'access']
            if len(behind) < 2:
                continue
            branching += 1
            # a lock moved behind another one leaves its way backs where they were: to an area the player has been in,
            # from which the lock is still reached
            ways = access_graph(G)
            for area in behind:
                backs = [target for target in G.successors(area)
                         if G.edges[area, target]['mode'] != 'access' and G.nodes[target]['type'] == 'access']
                assert any(nx.has_path(ways, target, lock) for target in backs), f'seed {seed}: {lock} strands a player'
            assert sum(bool(G.edges[lock, area].get('negated')) for area in behind) == 1, f'seed {seed}: {lock}'
            assert G.edges[lock, next(a for a in behind if G.nodes[a].get('outcome') == 'fail')].get('negated') \
                if any(G.nodes[a].get('outcome') == 'fail' for a in behind) else True
    assert branching > 50


def test_a_timed_lock_keeps_its_inputs_in_its_own_area():
    timed = 0
    for seed in range(120):
        G = generated(seed, 30)
        for lock in main_locks(G):
            if not G.nodes[lock].get('timed'):
                continue
            timed += 1
            [area] = access_parent(G, lock)
            assert G.nodes[lock]['anchored']
            assert all(G.has_edge(behind, area) for behind in access_children(G, lock)), f'seed {seed}: {lock}'
            for key in G.nodes[lock]['keys']:
                # a refill lies behind the lock, in the area it leads to
                places = [area] if G.nodes[key]['key_type'] == KeyType.PRIMARY else [area, *access_children(G, lock)]
                assert G.nodes[key]['anchored'] and access_parent(G, key)[0] in places, f'seed {seed}: {key}'
    assert timed > 20


@pytest.mark.parametrize('name', ['P19', 'P20', 'P22', 'P24', 'P25', 'P26'])
def test_only_the_twin_production_makes_a_timed_lock(name):
    for variant, expected in ((name, False), (name + 't', True)):
        G = base_graph()
        assert PRODUCTIONS[variant].apply(G, Random(0))
        [lock] = main_locks(G)[-1:]
        assert bool(G.nodes[lock].get('timed')) is expected


@pytest.mark.parametrize('name', ['P14', 'P18', 'P21', 'P24'])
def test_a_shortcut_leaves_a_longer_way_to_the_same_area(name):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    [shortcut] = [lock for lock in main_locks(G) if lock != 'L0']
    [behind] = access_children(G, shortcut)
    [way] = [lock for lock in G.nodes if G.nodes[lock].get('long_way')]
    assert G.nodes[way]['bypass'] and access_children(G, way) == [behind]
    G.remove_node(shortcut)
    assert behind in {node for node in G.nodes if G.nodes[node]['type'] == 'access'
                      and any(G.edges[u, node]['mode'] == 'access' for u in G.predecessors(node))}
    assert access_parent(G, way) == ['A0'], 'the longer way starts where the shortcut did'


def spares(G, lock):
    return [key for key in G.nodes[lock]['keys'] if G.nodes[key]['key_type'] == KeyType.SPARE]


@pytest.mark.parametrize('name, place', [('P25', 'fail'), ('P26', 'area')])
def test_a_stable_consumable_crossing_has_a_refill_for_every_input(name, place):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    [lock] = main_locks(G)[-1:]
    [fail] = [area for area in access_children(G, lock) if G.nodes[area].get('outcome') == 'fail']
    inputs = [key for key in G.nodes[lock]['keys'] if G.nodes[key]['key_type'] == KeyType.PRIMARY]
    refills = spares(G, lock)
    assert len(refills) == len(inputs) == 2
    assert {access_parent(G, key)[0] for key in refills} == {fail if place == 'fail' else 'A0'}
    assert all(G.nodes[key]['reusability'] == Reusability.CONSUMABLE for key in refills)
    assert G.nodes[lock]['open_mode'] == OpenMode.STABLE


def test_ebbing_passage_has_a_refill_on_the_far_side_for_every_input():
    G = base_graph()
    assert PRODUCTIONS['P24'].apply(G, Random(0))
    [shortcut] = [lock for lock in main_locks(G) if lock != 'L0']
    [behind] = access_children(G, shortcut)
    assert {access_parent(G, key)[0] for key in spares(G, shortcut)} == {behind} and len(spares(G, shortcut)) == 2


def test_recharge_lock_has_a_refill_behind_it_and_broken_cycle_has_none():
    for name, count in (('P23', 2), ('P17', 0)):
        G = base_graph()
        assert PRODUCTIONS[name].apply(G, Random(0))
        [lock] = main_locks(G)[-1:]
        assert len(spares(G, lock)) == count


def test_a_spare_is_no_input_of_the_gate():
    G = base_graph()
    assert PRODUCTIONS['P24'].apply(G, Random(0))
    assert PRODUCTIONS['P8'].apply(G, Random(0)), 'two inputs and refills: the lock still takes one more'
    G = base_graph()
    assert PRODUCTIONS['P24t'].apply(G, Random(0))
    before = set(G.nodes)
    assert PRODUCTIONS['P8'].apply(G, Random(0))
    _, [added], _ = new_nodes(G, before)
    assert G.nodes[added]['anchored'], 'an input added to a timed lock stays at hand'


@pytest.mark.parametrize('name, retried', [('P25', True), ('P26', True), ('P22', False), ('P15', False), ('P19', True),
                                           ('P20', True)])
def test_only_a_stable_crossing_with_enough_inputs_or_refills_can_be_retried(name, retried):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    [lock] = main_locks(G)[-1:]
    assert can_be_retried(G, lock) is retried


def test_a_longer_way_beside_a_shortcut_is_guarded_and_never_moved():
    found = 0
    heavy = {'P1b': 6, 'P1c': 6, 'P2b': 6, 'P2c': 6, 'P3b': 6, 'P3c': 6}
    for seed in range(60):
        G = generated(seed, 30, **heavy)
        for way in [node for node, data in G.nodes(data=True) if data.get('long_way')]:
            found += 1
            assert G.nodes[way]['anchored'] and G.nodes[way]['guarded']
            [behind] = access_children(G, way)
            [shortcut] = [lock for lock in G.predecessors(behind)
                          if G.nodes[lock]['type'] == 'lock' and not G.nodes[lock].get('bypass')]
            assert access_parent(G, way) == access_parent(G, shortcut), f'seed {seed}: {way}'
            near, far = sorted(G.nodes[way]['keys'], key=lambda key: access_parent(G, key)[0] == behind)
            assert access_parent(G, near) == access_parent(G, way) and G.nodes[near]['guarded']
            assert G.nodes[far]['anchored'] and access_parent(G, far) == [behind]
    assert found > 20


@pytest.mark.parametrize('name, inputs, access', [('P15', 2, AccessMode.FAILABLE), ('P16', 2, AccessMode.FAILABLE),
                                                  ('P19', 2, AccessMode.OPTIONAL), ('P20', 3, AccessMode.OPTIONAL),
                                                  ('P22', 2, AccessMode.FAILABLE), ('P25', 2, AccessMode.FAILABLE)])
def test_a_crossing_has_optional_inputs_and_its_success_area_has_the_access_it_names(name, inputs, access):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    [lock] = main_locks(G)[-1:]
    primary = [key for key in G.nodes[lock]['keys'] if G.nodes[key]['key_type'] == KeyType.PRIMARY and not G.nodes[key].get('trap')]
    assert len(primary) == inputs and {G.nodes[key]['access_mode'] for key in primary} == {AccessMode.OPTIONAL}
    [success] = [area for area in access_children(G, lock) if G.nodes[area].get('outcome') == 'success']
    assert G.nodes[success]['access_mode'] == access


def test_a_legendary_quest_has_a_fake_piece_among_its_inputs():
    G = base_graph()
    assert PRODUCTIONS['P15'].apply(G, Random(0))
    [lock] = main_locks(G)[-1:]
    assert sum(bool(G.nodes[key].get('trap')) for key in G.nodes[lock]['keys']) == 1
