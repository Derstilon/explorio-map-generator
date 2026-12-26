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
        applied += PRODUCTIONS['P9'].apply(G, Random(seed))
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


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d', 'P10'])
def test_a_way_in_beside_a_way_back_is_never_moved_or_turned_into_a_lock(name):
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0))
    assert PRODUCTIONS['P9'].apply(G, Random(0), allow_rare=True)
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


def test_a_passage_beside_a_way_back_from_a_fail_area_adds_only_the_way_in():
    G = base_graph()
    assert PRODUCTIONS['P7c'].apply(G, Random(0))
    [fail] = [node for node, data in G.nodes(data=True) if data.get('outcome') == 'fail']
    assert PRODUCTIONS['P9'].apply(G, Random(0), allow_rare=False) is False
    assert PRODUCTIONS['P9'].apply(G, Random(0), allow_rare=True)
    assert G.edges[fail, 'A0']['mode'] == 'returns', 'the way out stays visible'
    assert G.edges['A0', fail]['mode'] == 'secret' and G.edges['A0', fail]['found_from'] == fail
    assert PRODUCTIONS['P9'].apply(G, Random(0), allow_rare=True) is False


def test_no_passage_leads_into_a_fail_area_whose_lock_moved_away_from_its_way_back():
    G = base_graph()
    assert PRODUCTIONS['P7ao'].apply(G, Random(0)) and PRODUCTIONS['P1b'].apply(G, Random(0))
    [fail] = [node for node, data in G.nodes(data=True) if data.get('outcome') == 'fail']
    for seed in range(40):
        H = G.copy()
        PRODUCTIONS['P9'].apply(H, Random(seed), allow_rare=True)
        assert fail not in {v for _, v in secret_edges(H)}, seed


def test_a_way_back_to_the_fail_area_does_not_stop_a_passage_into_the_success_area():
    G = base_graph()
    assert PRODUCTIONS['P7ao'].apply(G, Random(0))
    [success] = [node for node, data in G.nodes(data=True) if data.get('outcome') == 'success']
    assert PRODUCTIONS['P9'].apply(G, Random(0), allow_rare=False)
    assert secret_edges(G) == sorted([('A0', success), (success, 'A0')])


@pytest.mark.parametrize('name', ['P6', 'P7c'])
def test_a_passage_around_a_temporary_lock_is_permanent(name):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    assert PRODUCTIONS['P9'].apply(G, Random(0), allow_rare=True)
    assert [G.edges[edge]['permanent'] for edge in secret_edges(G)] == [True] * len(secret_edges(G))


@pytest.mark.parametrize('seed', range(40))
def test_no_production_takes_away_a_way_back(seed, monkeypatch):
    monkeypatch.setattr('lock_and_key_productions.rules.RARE_CHANCE', 0.8)
    G, rng, ways = base_graph(), Random(seed), set()
    for _ in range(30):
        rng.choice(PRODUCTION_LIST).apply(G, rng)
        now = {(u, v) for u, v, mode in G.edges(data='mode') if mode == 'returns'}
        assert ways <= now
        ways = now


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


@pytest.mark.parametrize('name', ['P7c', 'P12a'])
def test_both_areas_behind_a_temporary_failable_lock_with_reusable_keys_have_a_way_back(name):
    shapes = set()
    for seed in range(20):
        G = base_graph()
        assert PRODUCTIONS[name].apply(G, Random(seed))
        areas = {data['outcome']: node for node, data in G.nodes(data=True) if 'outcome' in data}
        returns = {(u, v) for u, v, mode in G.edges(data='mode') if mode == 'returns'}
        assert (areas['fail'], 'A0') in returns and len(returns) == 2
        [target] = [v for u, v in returns if u == areas['success']]
        shapes.add('A0' if target == 'A0' else 'fail' if target == areas['fail'] else target)
    assert shapes == {'A0', 'fail'}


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
    assert sorted(access_parent(G, key)[0] for key in G.nodes[bypass]['keys']) == sorted([fail, success])
    assert (G.nodes[bypass]['lock_state'], G.nodes[bypass]['open_mode']) == (LockState.CLOSED, OpenMode.PERMANENT)
    assert {G.nodes[key]['reusability'] for key in G.nodes[bypass]['keys']} == {Reusability.REUSABLE}
    [main] = [lock for lock in locks if lock != bypass]
    assert {G.nodes[key]['access_mode'] for key in G.nodes[main]['keys']} == {AccessMode.FAILABLE}
    assert G.nodes[fail]['costly']
    assert G.nodes[success]['access_mode'] != AccessMode.FAILABLE, 'failing the lock never loses the goal'
    assert secret_edges(G) == [], 'no passage from the start'
    archetypes.tag_locks(CATALOGUE, G)
    assert 'archetype' not in G.nodes[bypass]


def test_an_optional_sequence_lock_has_one_way_ways_back_and_no_way_from_fail_to_success():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P7ao'].apply(G, Random(0))
    [lock], keys, areas = new_nodes(G, before)
    fail, success = (next(a for a in areas if G.nodes[a]['outcome'] == outcome) for outcome in ('fail', 'success'))
    returns = {(u, v) for u, v, mode in G.edges(data='mode') if mode == 'returns'}
    assert returns == {(success, fail), (fail, 'A0')}
    assert {G.nodes[key]['access_mode'] for key in keys} == {AccessMode.OPTIONAL}
    assert G.nodes[success]['access_mode'] == AccessMode.FAILABLE
    assert access_children(G, fail) == []


def test_tool_assist_leaves_the_spare_on_the_far_side():
    G = base_graph()
    before = set(G.nodes)
    assert PRODUCTIONS['P6'].apply(G, Random(0))
    _, keys, [behind] = new_nodes(G, before)
    assert {G.nodes[key]['key_type']: access_parent(G, key)[0] for key in keys} == {
        KeyType.PRIMARY: 'A0', KeyType.SPARE: behind}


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


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d'])
def test_a_lock_in_front_of_a_passage_entrance_gets_no_more_keys_or_clues(name):
    G, _ = graph_with_passage()
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(0))
    [lock], _, _ = new_nodes(G, before)
    assert G.nodes[lock]['skippable']
    keys = set(G.nodes[lock]['keys'])
    for seed in range(20):
        PRODUCTIONS['P8'].apply(G, Random(seed))
    assert G.nodes[lock]['keys'] == keys


def test_variant_d_needs_a_passage_entrance_in_the_area():
    G = base_graph()
    assert PRODUCTIONS['P2d'].apply(G, Random(0)) is False


def test_variant_d_does_not_take_a_passage_by_its_far_end():
    G, behind = graph_with_passage()
    # only the far end is in an area variant d accepts
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE
    G.nodes[behind]['access_mode'] = AccessMode.OPTIONAL
    assert PRODUCTIONS['P2d'].apply(G, Random(0)) is False


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d'])
def test_a_passage_never_moves_into_a_failable_area(name):
    G, _ = graph_with_passage()
    G.nodes['A0']['access_mode'] = AccessMode.FAILABLE
    assert PRODUCTIONS[name].apply(G, Random(0)) is False


@pytest.mark.parametrize('name', ['P2d', 'P3d', 'P4d'])
def test_what_is_behind_a_lock_in_front_of_a_passage_entrance_can_be_skipped(name):
    G, _ = graph_with_passage()
    before = set(G.nodes)
    assert PRODUCTIONS[name].apply(G, Random(0))
    [lock], keys, [behind] = new_nodes(G, before)
    assert G.nodes[lock]['access_mode'] == AccessMode.OPTIONAL
    assert G.nodes[behind]['access_mode'] == AccessMode.FAILABLE
    assert all(G.nodes[key]['access_mode'] == AccessMode.FAILABLE for key in keys if key in G.nodes[behind]['keys'])
    # what is built there later is just as skippable
    for seed in range(20):
        for later in ('P1a', 'P2a', 'P3a'):
            H = G.copy()
            for data in (H.nodes[node] for node in H):
                data.update({field: set(data[field]) for field in ('keys', 'locks') if field in data})
            before = set(H.nodes)
            assert PRODUCTIONS[later].apply(H, Random(seed))
            [new_lock], _, areas = new_nodes(H, before)
            if access_parent(H, new_lock) == [behind]:
                assert {H.nodes[area]['access_mode'] for area in areas} == {AccessMode.FAILABLE}


@pytest.mark.parametrize('seed', range(100))
def test_nothing_required_is_behind_a_skippable_lock(seed):
    G = generate(seed, 40, weights={name: 6 if name in ('P2d', 'P3d', 'P4d', 'P9') else 1 for name in PRODUCTIONS},
                 environment_biomes=False, encounter_biomes=False)
    skippable = {node for node, data in G.nodes(data=True) if data.get('skippable')}
    [start] = [node for node, data in G.nodes(data=True) if data.get('role') == 'start']
    without = G.subgraph(set(G) - skippable)
    reachable = nx.descendants(nx.subgraph_view(without, filter_edge=lambda u, v: without.edges[u, v]['mode'] == 'access'),
                               start)
    behind = set(without) - reachable - {start}
    assert all(G.nodes[node]['access_mode'] != AccessMode.REQUIRED for node in behind)
    assert all(G.nodes[node].get('role') != 'goal' for node in behind)
    assert all(G.nodes[node]['lock'] in behind | skippable for node in behind if G.nodes[node]['type'] == 'key')


def passage_entrances(G):
    return {(u, v) for u, v in secret_edges(G) if G.edges[u, v]['entrance']}


@pytest.mark.parametrize('name', sorted(PRODUCTIONS))
def test_no_production_moves_a_passage_into_failable_content(name):
    for seed in range(20):
        G, _ = graph_with_passage()
        before = passage_entrances(G)
        PRODUCTIONS[name].apply(G, Random(seed), allow_rare=True)
        for area, _ in passage_entrances(G) - before:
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
    return (all(G.nodes[key]['reusability'] == Reusability.REUSABLE for key in G.nodes[lock]['keys'])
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
    [clue] = [node for node, data in G.nodes(data=True) if data.get('anchored') and data['type'] == 'key']
    for name in ('P1c', 'P2c', 'P3c'):
        PRODUCTIONS[name].apply(G, Random(seed))
    assert access_parent(G, clue) == ['A0']
    assert all(G.nodes[key]['access_mode'] == AccessMode.OPTIONAL for key in G.nodes[G.nodes[clue]['lock']]['keys'])


@pytest.mark.parametrize('name', ['P1b', 'P2b', 'P3b'])
def test_a_trapped_chest_is_never_locked_away(name):
    G, _ = graph_with_tripwire()
    assert PRODUCTIONS['P1m'].apply(G, Random(0))
    assert PRODUCTIONS[name].apply(G, Random(0)) is False, 'the chest is the only closed lock'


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


def test_a_side_lock_stays_open_and_its_key_is_never_used_up():
    G, _ = graph_with_passage()
    assert PRODUCTIONS['P10'].apply(G, Random(0))
    [lock] = [node for node, data in G.nodes(data=True) if data.get('bypass')]
    assert G.nodes[lock]['open_mode'] == OpenMode.PERMANENT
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


def test_a_side_lock_replaces_a_passage_and_has_its_only_key_behind_it():
    G, behind = graph_with_passage()
    before = set(G.nodes)
    assert PRODUCTIONS['P10'].apply(G, Random(0))
    [lock], keys, _ = new_nodes(G, before)
    assert secret_edges(G) == [] and G.nodes[lock]['bypass']
    assert access_parent(G, lock) == ['A0'] and access_children(G, lock) == [behind]
    assert [access_parent(G, key)[0] for key in keys] == [behind]
    assert PRODUCTIONS['P9'].apply(G, Random(0)) is False, 'no passage beside the side lock'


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


@pytest.mark.parametrize('name', ['P6', 'P7c'])
def test_a_passage_is_secret_from_outside_and_by_chance_from_both_sides(name):
    G = base_graph()
    assert PRODUCTIONS[name].apply(G, Random(0))
    seen = []
    for seed in range(200):
        H = G.copy()
        assert PRODUCTIONS['P9'].apply(H, Random(seed), allow_rare=True)
        [side] = {H.edges[edge]['secret_from'] for edge in secret_edges(H)}
        seen.append(side)
    assert set(seen) == {'outside', 'both'}
    assert seen.count('outside') > 2 * seen.count('both')


def test_the_only_way_out_of_a_fail_area_is_never_secret_from_inside(monkeypatch):
    monkeypatch.setattr('lock_and_key_productions.rules.BOTH_SIDES_CHANCE', 1)
    G = base_graph()
    assert PRODUCTIONS['P7a'].apply(G, Random(0))
    [fail] = [node for node, data in G.nodes(data=True) if data.get('outcome') == 'fail']
    into_fail = 0
    for seed in range(40):
        H = G.copy()
        assert PRODUCTIONS['P9'].apply(H, Random(seed), allow_rare=True)
        for edge in secret_edges(H):
            assert H.edges[edge]['secret_from'] == ('outside' if fail in edge else 'both')
            into_fail += fail in edge
    assert into_fail
