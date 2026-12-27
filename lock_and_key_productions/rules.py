"""Graph-grammar productions: P1–P9 from productions.md, P10–P12 from the owner's later decisions.

Each production matches a small pattern (an area, an area with a lock, an area
with a key, ...) with find_isomorphisms, picks one match with the seeded RNG
and rewrites the graph around it. Variants a/b/c insert the new lock in front
of a new empty area (a), an existing closed lock (b) or an existing key (c).
Fillers also have a variant d: it moves the entrance of a secret passage from
the matched area behind the new lock. A passage never moves into a failable area
or behind a failable lock, so Death trap has no variant d. A passage that
replaced a way back never moves.

Numbering follows the product sheet (owner decision 2026-11-26): 4 = Ambush,
5 = Tripwire. Where the sheet and productions.md disagree on a lock's
attributes, the sheet wins: P3's lock is CLOSED, Ambush is XOR with a
consumable key, and P7a's lock is FAILABLE.

Roles (proposal for part 4 of the epic): `spread` moves keys and locks deeper,
`filler` adds an obstacle, `objective` puts the zone's goal behind a main-objective
lock, `meta` tunes an existing lock.

Access: a production's new areas and keys take the access mode (`X` in
productions.md) of the matched area, lock or key unless the production sets
one. FAILABLE means two different things: on an area or key, content the player
can lose access to; on a lock, that the lock itself can be failed. Only P5, P6
and P7 build failable locks. An ordinary lock in failable content (a chest in a
failable area) is OPTIONAL and keeps its archetype.

Edge modes besides `access` and `unlocks`: `returns` (a one-way way back from one area to another) and `secret` (a
secret passage, added in both directions). A passage is found from inside: `found_from` names the area it is found
in, so from outside it is no help to a player who was never there. Both are tagged `permanent` when the lock they lead
around is stable (it shuts again), so nothing left behind it is ever cut off. The two may look alike; a one-way way back is used
once (its entrance opens, crumbles and shuts).

A `bypass` lock is a second way past something, with a `secret` key on the hard side and an ordinary key on the other.
It is an addition, not an archetype of its own. After a failed lock it leads from the fail area to the success area, and
that fail area is tagged `costly`: content has to make the long way visibly worse. The lock and its key in the fail
area are `guarded`, so the long way has a price already. P10 puts one in place of a secret
passage: a hidden key skips the lock from outside, an ordinary one makes the way back easy.

P11 puts a key in a Death trap's fail area that `disarms` the trap: a consolation for falling.

Required content gets a choice of two (P12a, P12b) only where a wrong pick cannot lose the goal: it can be retried, or
the fail area leads on. Such a lock and its right key are `anchored`: no production moves them apart.

Keys: `trap` marks an input that triggers the lock's fail state when used. On a NOR lock every primary key is a trap; other
locks have an ordinary key too. A trap key never lies in an area without an ordinary key: its area has to hold one for
another lock when it is added (beside_a_key), and whatever moves a key away leaves a new one there.

`guarded` marks a danger around getting a key, or around a lock. Pick your poison's consumable keys, Ambush's key, and
the lock and key on the long way from a fail area are guarded, which is their price. Nothing guarded is put behind
another lock.

P1m puts a chest around a Tripwire's trigger: the chest is `trapped`, so opening it (with a key of its own, needed for
nothing else) sets the trigger off. It always comes with a clue. The area inside the chest is `bait`: no production
builds in it, so nothing the player needs is ever in there, and it may hold a trap key alone.

A lock that opens two areas (a success and a fail one, or two choices) is a branch: its two doors have opposite states, so
the edge into the fail area (the second choice, without one) is `negated`, and every area behind it has a one-way way back
to the area in front of the lock (two_outcomes), so no part of the three is cut off.

The AND cells of P13 to P26 (owner decisions 2026-12-27): an input is active while it is in place, so an open lock starts with
every input in place. A shortcut (P14, P18, P21, P24) comes with a longer way to the same area: a `long_way` bypass lock,
anchored, so the shortcut loses only the short way. Stable consumable crossings (P25, P26) hold a spare consumable in the fail
area, and Ebbing passage one behind its lock, so the lock can be reset. The cells that work against a clock (P19, P20, P22, P24,
P25, P26) also have a twin production `t` whose lock is `timed`: the lock and every input are `anchored`, so the inputs stay in
its area with no other lock between, and no production separates them.

Rare matches: a secret passage into a fail area is unusual, so P9 and P9b use such a match only with RARE_CHANCE.
"""
from dataclasses import dataclass
from random import Random
from typing import Callable

import networkx as nx

from nodes import Access, AccessMode, Key, KeyType, Lock, LockState, LogicGate, OpenMode, Reusability
from .utils import find_isomorphisms

R, C = Reusability.REUSABLE, Reusability.CONSUMABLE
PRIMARY, SPARE, CLUE = KeyType.PRIMARY, KeyType.SPARE, KeyType.CLUE
REQUIRED, OPTIONAL, FAILABLE = AccessMode.REQUIRED, AccessMode.OPTIONAL, AccessMode.FAILABLE


# chance that a production may use the matches its `rare` check marks
RARE_CHANCE = 0.1


def not_failable(access_mode) -> bool:
    return access_mode != FAILABLE


def area_pattern(**conditions) -> nx.DiGraph:
    pattern = nx.DiGraph()
    pattern.add_node('area', type='access', **conditions)
    return pattern


def area_with(kind: str, **conditions) -> nx.DiGraph:
    """An area and a lock or key standing in it."""
    pattern = area_pattern()
    pattern.add_node(kind, type=kind, **conditions)
    pattern.add_edge('area', kind, mode='access')
    return pattern


ANY_AREA = area_pattern()
SAFE_AREA = area_pattern(access_mode=not_failable)
# A closed NOR lock (Death trap) stays put: its trap key forces the player into the fail area, from which they retry, so
# the key, the lock and the way back belong in one area.
# A guarded lock stays with its danger.
MOVABLE_LOCK = area_with('lock', lock_state=LockState.CLOSED, logic_gate=lambda gate: gate != LogicGate.NOR,
                         anchored=lambda anchored: not anchored, guarded=lambda guarded: not guarded)
# a trap key is not hidden behind a lock of its own: it has to be one of the choices. An anchored key stays where it
# is: a trapped chest's clue has to be found before the chest is opened. A guarded key has its price already
AREA_KEY = area_with('key', trap=lambda trap: not trap, anchored=lambda anchored: not anchored,
                     guarded=lambda guarded: not guarded)


# a trigger that is set off once: the only trap that still makes sense as the content of a chest
TRIGGER_KEY = area_with('key', trap=True)


def goal_area_pattern() -> nx.DiGraph:
    """An area that is not failable and holds the zone's goal key."""
    pattern = area_pattern(access_mode=not_failable)
    pattern.add_node('goal', type='key', role='goal')
    pattern.add_edge('area', 'goal', mode='access')
    return pattern


SAFE_AREA_WITH_GOAL = goal_area_pattern()


def add_lock(G, area, gate, state, mode, access) -> str:
    lock = Lock.add_new_lock(G, gate, state, mode, access)
    Access.add_access_edge(G, area, lock)
    return lock


def move(G, node, from_area, to_area):
    """Move a lock or key from one area to another."""
    G.remove_edge(from_area, node)
    G.nodes[from_area]['locks' if G.nodes[node]['type'] == 'lock' else 'keys'].discard(node)
    Access.add_access_edge(G, to_area, node)


def content_access(G, area, node=None):
    """Access mode of content built around a node of this area: the node's own, unless the area is failable.

    A failable lock says nothing about its surroundings, so there the area's mode counts.
    """
    area_mode = G.nodes[area]['access_mode']
    if node is None or area_mode == FAILABLE:
        return area_mode
    data = G.nodes[node]
    return area_mode if data['type'] == 'lock' and data['access_mode'] == FAILABLE else data['access_mode']


def add_trap_key(G, usage, lock, area, access):
    """An input that triggers the lock's fail state when used."""
    G.nodes[Key.add_new_key(G, usage, PRIMARY, lock, area, access)]['trap'] = True


def lock_in_front(G, match, gate, state, mode):
    """Shared start of the a/b/c/d variants: a new lock in the matched area, opening to a new area.

    Variant b moves the matched lock, c the matched key and d the matched secret-passage entrance behind the
    new lock. Returns (area, new lock, new area, access mode X).
    """
    area = match['area']
    moved = match.get('lock') or match.get('key')
    access = content_access(G, area, moved)
    lock = add_lock(G, area, gate, state, mode, OPTIONAL if access == FAILABLE else access)
    behind = Access.add_new_access(G, lock, access)
    if moved:
        move(G, moved, area, behind)
    move_passage_entrance(G, match, behind)
    return area, lock, behind, access


def chest(G, rng, match):
    area, lock, _, _ = lock_in_front(G, match, LogicGate.AND, LockState.CLOSED, OpenMode.BISTABLE)
    Key.add_new_key(G, C, PRIMARY, lock, area)


def trapped_chest(G, rng, match):
    """A chest around a trap key: opening the chest sets the trigger off."""
    area, lock, behind, _ = lock_in_front(G, match, LogicGate.AND, LockState.CLOSED, OpenMode.BISTABLE)
    G.nodes[lock]['trapped'] = True
    G.nodes[behind]['bait'] = True
    # nobody has to open this chest, wherever it stands
    Key.add_new_key(G, C, PRIMARY, lock, area, OPTIONAL)
    G.nodes[Key.add_new_key(G, R, CLUE, lock, area, OPTIONAL)]['anchored'] = True


def gate(G, rng, match):
    area, lock, behind, _ = lock_in_front(G, match, LogicGate.OR, LockState.CLOSED, OpenMode.STABLE)
    Key.add_new_key(G, R, PRIMARY, lock, area)
    Key.add_new_key(G, R, PRIMARY, lock, behind)


def decision(G, rng, match):
    area, lock, _, _ = lock_in_front(G, match, LogicGate.OR, LockState.CLOSED, OpenMode.BISTABLE)
    Key.add_new_key(G, R, CLUE, lock, area)
    choices = 2 if G.nodes[lock]['access_mode'] == REQUIRED else 1  # where the player has to pass, there is a choice
    for _ in range(choices):
        G.nodes[Key.add_new_key(G, C, PRIMARY, lock, area)]['guarded'] = True


def ambush(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.XOR, LockState.OPEN, OpenMode.STABLE, OPTIONAL)
    behind = Access.add_new_access(G, lock, OPTIONAL)
    # this key reopens the way after the fight; what holds it open on entry and shuts it is not part of the graph
    G.nodes[Key.add_new_key(G, C, PRIMARY, lock, behind, OPTIONAL)]['guarded'] = True
    move_passage_entrance(G, match, behind)


def tripwire(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.NOR, LockState.OPEN, OpenMode.BISTABLE, FAILABLE)
    behind = Access.add_new_access(G, lock, FAILABLE)
    add_trap_key(G, C, lock, area, OPTIONAL)
    add_return(G, behind, area)


def tool_assist(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.OR, LockState.CLOSED, OpenMode.STABLE, FAILABLE)
    behind = Access.add_new_access(G, lock, FAILABLE)
    Key.add_new_key(G, C, PRIMARY, lock, area, OPTIONAL)
    Key.add_new_key(G, C, SPARE, lock, behind)  # the way back


def two_outcomes(G, area, lock, first: tuple, second: tuple) -> list:
    """Open two areas behind one lock: each tuple is (outcome, access mode). Returns the new areas in that order.

    The two ways in are two doors whose states are opposite: the lock opens one exactly when it does not open the other.
    The edge into the fail area (the second one, with no fail area) is `negated`. From a failed area there is no way on
    to the success area, so each area has a way back to the area in front of the lock: the three areas are never
    split into parts the player cannot walk between.
    """
    negated = next((index for index, (outcome, _) in enumerate((first, second)) if outcome == 'fail'), 1)
    areas = []
    for index, (outcome, access) in enumerate((first, second)):
        behind = Access.add_new_access(G, lock, access)
        G.nodes[behind]['outcome'] = outcome
        if index == negated:
            G.edges[lock, behind]['negated'] = True
        add_return(G, behind, area)
        areas.append(behind)
    return areas


def permanence(G, behind) -> dict:
    """Edge attributes of a way out of the area behind a lock: `permanent` when the lock can shut again."""
    locks = [lock for lock in G.predecessors(behind) if G.nodes[lock]['type'] == 'lock']
    return {'permanent': True} if any(G.nodes[lock]['open_mode'] == OpenMode.STABLE for lock in locks) else {}


def add_return(G, behind, area):
    G.add_edge(behind, area, mode='returns', **permanence(G, behind))


def add_secret_passage(G, area, behind, only_way_back=False):
    """A secret passage both ways; the edge from `area` is its entrance.

    A passage never moves into a failable area or behind a failable lock. One that stands in for a way back
    (only_way_back) never moves at all: behind another lock, it would not lead back any more.
    """
    shared = {'mode': 'secret', 'found_from': behind, **permanence(G, behind)}
    if only_way_back:
        shared['only_way_back'] = True
    G.add_edge(area, behind, entrance=True, **shared)
    G.add_edge(behind, area, entrance=False, **shared)


def move_passage_entrance(G, match, new_area):
    """Variant d: rebind the matched passage's entrance from the matched area to new_area."""
    if 'exit' not in match:
        return
    area, exit_area = match['area'], match['exit']
    forward, backward = dict(G.edges[area, exit_area]), dict(G.edges[exit_area, area])
    G.remove_edges_from([(area, exit_area), (exit_area, area)])
    G.add_edge(new_area, exit_area, **forward)
    G.add_edge(exit_area, new_area, **backward)


def passage_pattern(**area_conditions) -> nx.DiGraph:
    """An area holding the entrance of a secret passage, and the area the passage leads to.

    Neither a passage to a fail area nor one that replaced a way back: it can be the only way out, which must not end
    up behind another lock.
    """
    pattern = area_pattern(**area_conditions)
    pattern.add_node('exit', type='access', outcome=lambda outcome: outcome != 'fail')
    pattern.add_edge('area', 'exit', mode='secret', entrance=True, only_way_back=lambda only: not only)
    pattern.add_edge('exit', 'area', mode='secret')
    return pattern


AREA_PASSAGE = passage_pattern()
SAFE_AREA_PASSAGE = passage_pattern(access_mode=not_failable)


def add_sequence_lock(G, area, success_access, key_access) -> tuple:
    """An AND lock with a trap key in front of a fail area and a success area. Returns (fail, success)."""
    lock = add_lock(G, area, LogicGate.AND, LockState.CLOSED, OpenMode.BISTABLE, FAILABLE)
    Key.add_new_key(G, C, PRIMARY, lock, area, key_access)
    add_trap_key(G, C, lock, area, key_access)
    return tuple(two_outcomes(G, area, lock, ('fail', FAILABLE), ('success', success_access)))


def add_bypass(G, outer, inner, secret_side):
    """A second way from `outer` to `inner`, through a lock with a key on each side; the one on secret_side is hidden."""
    lock = add_lock(G, outer, LogicGate.OR, LockState.CLOSED, OpenMode.BISTABLE, OPTIONAL)
    G.nodes[lock]['bypass'] = True
    G.add_edge(lock, inner, mode='access', weight=.5)
    for side in (outer, inner):
        key = Key.add_new_key(G, R, PRIMARY, lock, side)
        if side == secret_side:
            G.nodes[key]['secret'] = True
    Access.recompute_depths(G)
    return lock


def add_long_way(G, fail, success):
    """From a fail area on to the success area, at a cost; the way back from there is the hidden one."""
    G.nodes[fail]['costly'] = True
    lock = add_bypass(G, fail, success, secret_side=success)
    [key] = G.nodes[lock]['keys'] & G.nodes[fail]['keys']
    G.nodes[key]['guarded'] = True
    G.nodes[lock]['guarded'] = True


def sequence_lock(G, rng, match):
    """Objective: the goal moves into the success area. The lock is failable, so the fail area leads on to the success
    area: failing costs the short way, never the goal."""
    area = match['area']
    access = G.nodes[area]['access_mode']
    fail, success = add_sequence_lock(G, area, access, FAILABLE)
    move(G, match['goal'], area, success)
    add_long_way(G, fail, success)


def optional_sequence_lock(G, rng, match):
    """Nothing the player needs lies behind it, so failing loses the success area."""
    area = match['area']
    add_sequence_lock(G, area, FAILABLE, OPTIONAL)


def add_choice_of_two(G, area, mode, usage) -> tuple:
    """An XOR lock with the right key and a trap key, in front of a success and a fail area; the goal of the matched
    area moves into the success area. Returns (fail, success)."""
    access = G.nodes[area]['access_mode']
    lock = add_lock(G, area, LogicGate.XOR, LockState.CLOSED, mode, FAILABLE)
    G.nodes[lock]['anchored'] = True
    G.nodes[Key.add_new_key(G, usage, PRIMARY, lock, area, OPTIONAL)]['anchored'] = True
    add_trap_key(G, usage, lock, area, OPTIONAL)
    success, fail = two_outcomes(G, area, lock, ('success', access), ('fail', FAILABLE))
    return fail, success


def quick_choice(G, rng, match):
    """A wrong pick costs a trip through the fail area and can be tried again, so the keys are never used up."""
    area = match['area']
    fail, success = add_choice_of_two(G, area, OpenMode.STABLE, R)
    move(G, match['goal'], area, success)


def cipher(G, rng, match):
    """A wrong pick seals the lock for good, and the fail area leads on to the success area the long way."""
    area = match['area']
    fail, success = add_choice_of_two(G, area, OpenMode.BISTABLE, C)
    [lock] = G.predecessors(success)
    G.nodes[Key.add_new_key(G, R, CLUE, lock, area, OPTIONAL)]['anchored'] = True  # one attempt, so no blind pick
    move(G, match['goal'], area, success)
    add_long_way(G, fail, success)


def gambit(G, rng, match):
    area = match['area']
    access = G.nodes[area]['access_mode']
    lock = add_lock(G, area, LogicGate.OR, LockState.CLOSED, OpenMode.BISTABLE, FAILABLE)
    Key.add_new_key(G, C, PRIMARY, lock, area, access)
    Key.add_new_key(G, C, SPARE, lock, area, access)
    two_outcomes(G, area, lock, ('choice', FAILABLE), ('choice', FAILABLE))


def death_trap(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.NOR, LockState.CLOSED, OpenMode.STABLE, FAILABLE)
    add_trap_key(G, R, lock, area, OPTIONAL)
    Key.add_new_key(G, R, CLUE, lock, area, OPTIONAL)
    # failing forces the player in: the way back out is what lets them retry
    two_outcomes(G, area, lock, ('success', OPTIONAL), ('fail', FAILABLE))


def primary_key(G, lock):
    return next((key for key in sorted(G.nodes[lock]['keys']) if G.nodes[key]['key_type'] == PRIMARY), None)


def complexity_increase(G, rng, match):
    lock = match['lock']
    data = G.nodes[lock]
    key = primary_key(G, lock)
    if G.nodes[key].get('trap'):  # one more of the same
        add_trap_key(G, G.nodes[key]['reusability'], lock, match['area'], G.nodes[key]['access_mode'])
        return
    key_type = PRIMARY if data['logic_gate'] == LogicGate.AND and data['lock_state'] == LockState.CLOSED else CLUE
    usage = G.nodes[key]['reusability']
    added = Key.add_new_key(G, usage, key_type, lock, match['area'], content_access(G, match['area'], lock))
    if data.get('timed'):  # an input of a timed lock stays at hand
        G.nodes[added]['anchored'] = True


def failure_decrease(G, rng, match):
    add_secret_passage(G, match['area'], match['behind'])


def spare_to_passage(G, rng, match):
    """A secret passage instead of the tool left on the far side."""
    lock, spare = match['lock'], match['spare']
    G.nodes[lock]['keys'].discard(spare)
    G.nodes[match['behind']]['keys'].discard(spare)
    G.remove_node(spare)
    add_secret_passage(G, match['area'], match['behind'], only_way_back=True)


def passage_to_secret_lock(G, rng, match):
    """The secret passage becomes a lock: skipping from outside takes a hidden key, coming back an ordinary one."""
    area, behind = match['area'], match['exit']
    # the lock being skipped stays beside the new one: moved deeper, the way out through it would end behind a lock the
    # player who came in the secret way never opened
    G.nodes[lock_between(G, area, behind)]['anchored'] = True
    G.remove_edges_from([(area, behind), (behind, area)])
    add_bypass(G, area, behind, secret_side=area)


def lock_between(G, area, behind):
    """The lock standing in `area` that opens to `behind`, or None."""
    return next((lock for lock in G.predecessors(behind) if G.nodes[lock]['type'] == 'lock' and G.has_edge(area, lock)),
                None)


def can_become_a_secret_way_in(G, match):
    """The passage skips a lock standing in its area, and no one-way back leaves the area behind it: with a secret way
    in, a player who failed could walk in, take that way back and be left in the fail area."""
    one_way_back = any(mode == 'returns' for _, _, mode in G.out_edges(match['exit'], data='mode'))
    return lock_between(G, match['area'], match['exit']) is not None and not one_way_back


def disarm(G, rng, match):
    fail = match['behind']
    key = Key.add_new_key(G, R, SPARE, match['lock'], fail)
    G.nodes[key]['disarms'] = True


def return_to_passage(G, rng, match):
    """A secret passage instead of the one-way back: it leads out of the area too."""
    G.remove_edge(match['behind'], match['area'])
    add_secret_passage(G, match['area'], match['behind'], only_way_back=True)


def complexity_pattern() -> nx.DiGraph:
    """A lock in an area that can take one more key: not OR, not the entrance, and not failable unless it is a NOR
    lock, whose keys are all traps.

    The production also needs the lock to have a primary key and fewer than 3 inputs (can_take_a_key).
    """
    def fits(data):
        return (data['logic_gate'] != LogicGate.OR
                and (data['access_mode'] != FAILABLE or data['logic_gate'] == LogicGate.NOR)
                and data['open_mode'] != OpenMode.DUNGEON and not data.get('trapped'))
    return area_with('lock', where=fits)


def failable_passage_pattern() -> nx.DiGraph:
    """An area, a failable closed lock in it, and a failable area behind the lock, with no secret passage yet.

    The production also needs the area behind to have no passage at all (no_passage_behind), so a passage whose
    entrance was moved deeper is not added again. A way back to the area rules out a match too.
    """
    pattern = area_with('lock', access_mode=FAILABLE, lock_state=LockState.CLOSED)
    pattern.add_node('behind', type='access', access_mode=FAILABLE)
    pattern.add_edge('lock', 'behind', mode='access')
    return pattern


def far_spare_pattern() -> nx.DiGraph:
    """A failable stable lock with a spare key behind it (Tool assist)."""
    pattern = failable_passage_pattern()
    pattern.nodes['lock'].update(open_mode=OpenMode.STABLE, logic_gate=LogicGate.OR)
    pattern.add_node('spare', type='key', key_type=SPARE)
    pattern.add_edge('behind', 'spare', mode='access')
    pattern.add_edge('spare', 'lock', mode='unlocks')
    return pattern


def death_trap_pattern() -> nx.DiGraph:
    """A Death trap's lock and its fail area."""
    pattern = nx.DiGraph()
    pattern.add_node('lock', type='lock', logic_gate=LogicGate.NOR, lock_state=LockState.CLOSED)
    pattern.add_node('behind', type='access', outcome='fail')
    pattern.add_edge('lock', 'behind', mode='access')
    return pattern


def way_back_pattern() -> nx.DiGraph:
    """A fail area with a one-way back, and the area it leads to."""
    pattern = area_pattern()
    pattern.add_node('behind', type='access', outcome='fail')
    pattern.add_edge('behind', 'area', mode='returns')
    return pattern


def add_longer_way(G, area, behind):
    """The way the shortcut saves the player: a second way from `area` to `behind`, through a lock with an ordinary key
    on each side. It stays beside the shortcut, so losing the shortcut loses only the short way, and it is `guarded`:
    the near key and the lock carry a danger, which is the price of not taking the shortcut."""
    lock = add_bypass(G, area, behind, secret_side=None)
    G.nodes[lock]['long_way'] = True
    for node in (lock, *G.nodes[lock]['keys']):
        G.nodes[node]['anchored'] = True
    # the longer way has its price: getting its near key is dangerous, as on the long way from a fail area
    [near] = G.nodes[lock]['keys'] & G.nodes[area]['keys']
    G.nodes[near]['guarded'] = G.nodes[lock]['guarded'] = True


def shortcut(G, match, mode, usages, behind_usage=None, behind_type=PRIMARY, returns=False):
    """An open AND lock that leads to a shortcut: nothing the player needs lies behind it, and a longer way leads there
    as well. Its inputs lie in front of it, and one more behind it when `behind_usage` is given, so the way can be set
    up again from either side. Every input is in place at the start, so the lock starts open."""
    area = match['area']
    lock = add_lock(G, area, LogicGate.AND, LockState.OPEN, mode, OPTIONAL)
    behind = Access.add_new_access(G, lock, OPTIONAL)
    for usage in usages:
        Key.add_new_key(G, usage, PRIMARY, lock, area, OPTIONAL)
    if behind_usage:
        Key.add_new_key(G, behind_usage, behind_type, lock, behind, OPTIONAL)
    add_longer_way(G, area, behind)
    if returns:
        add_return(G, behind, area)
    return lock


def timed(build):
    """The same production, but the lock is `timed`: it works against a clock, so its inputs have to be at hand. The lock
    and its inputs are `anchored`, so no production moves them apart, or puts another lock between them."""
    def build_timed(G, rng, match):
        lock = build(G, rng, match)
        G.nodes[lock]['timed'] = True
        for node in (lock, *G.nodes[lock]['keys']):
            G.nodes[node]['anchored'] = True
    return build_timed


def borrowed_support(G, rng, match):
    """Reusable supports hold the shortcut up for good; what one is taken for elsewhere is lost with it."""
    return shortcut(G, match, OpenMode.BISTABLE, (R, R))


def toll_path(G, rng, match):
    """Every payment is spent once, and the way stays open; refusing one closes the shortcut for good."""
    lock = shortcut(G, match, OpenMode.BISTABLE, (C, C))
    G.nodes[lock]['guarded'] = True  # the guard asking for the payments
    return lock


def maintained_passage(G, rng, match):
    """The way is open while its reusable inputs stay in place, and open again once they are back; it shuts behind
    whoever is on it, so the area behind leads back."""
    return shortcut(G, match, OpenMode.STABLE, (R, R), returns=True)


def ebbing_passage(G, rng, match):
    """The way ebbs shut and is brought back by consumables; a refill lies on the far side."""
    lock = shortcut(G, match, OpenMode.STABLE, (C, C), C, SPARE, returns=True)
    [behind] = [node for node in G.successors(lock) if G.nodes[node]['type'] == 'access']
    Key.add_new_key(G, C, SPARE, lock, behind, OPTIONAL)  # one refill for each input
    return lock


def closed_passage(G, match, mode, usage, shuts_again, refill=False):
    """A closed AND lock with two inputs, in front of a new area."""
    area = match['area']
    access = G.nodes[area]['access_mode']
    lock = add_lock(G, area, LogicGate.AND, LockState.CLOSED, mode, access)
    behind = Access.add_new_access(G, lock, access)
    for _ in range(2):
        Key.add_new_key(G, usage, PRIMARY, lock, area, access)
    if shuts_again:
        add_return(G, behind, area)
    if refill:
        for _ in range(2):
            Key.add_new_key(G, C, SPARE, lock, behind, access)
    return lock


def advanced_puzzle(G, rng, match):
    return closed_passage(G, match, OpenMode.BISTABLE, R, shuts_again=False)


def broken_cycle(G, rng, match):
    return closed_passage(G, match, OpenMode.STABLE, R, shuts_again=True)


def recharge_lock(G, rng, match):
    return closed_passage(G, match, OpenMode.STABLE, C, shuts_again=True, refill=True)


def crossing(G, match, state, mode, usage, *, fake=False, success_access=FAILABLE, refill=None, inputs=2, guarded=False):
    """A failable AND lock with `inputs` inputs in front of a success and a fail area. Both lead back to the area before
    the lock (see two_outcomes). `fake` adds a look-alike input that triggers the failure; `guarded` makes each input
    dangerous to get. `refill` ('fail' or 'area') adds one spare consumable per input, in the fail area or as a depot
    in the lock's own area: a spare makes up for a spent input and is no input of the gate, and it lets a failed
    crossing be tried again. Where the lock is bistable, failing loses the success area, so it counts as content the
    player can lose."""
    area = match['area']
    lock = add_lock(G, area, LogicGate.AND, state, mode, FAILABLE)
    for _ in range(inputs):
        key = Key.add_new_key(G, usage, PRIMARY, lock, area, OPTIONAL)
        if guarded:
            G.nodes[key]['guarded'] = True
    if fake:
        add_trap_key(G, usage, lock, area, OPTIONAL)
    success, fail = two_outcomes(G, area, lock, ('success', success_access), ('fail', FAILABLE))
    if refill:  # one refill for each input, in the fail area or, as a depot, in the lock's own area
        for _ in range(inputs):
            Key.add_new_key(G, C, SPARE, lock, fail if refill == 'fail' else area, FAILABLE if refill == 'fail' else OPTIONAL)
    return lock


def legendary_quest(G, rng, match):
    return crossing(G, match, LockState.CLOSED, OpenMode.BISTABLE, R, fake=True)


def fragile_balance(G, rng, match):
    return crossing(G, match, LockState.OPEN, OpenMode.BISTABLE, R)


def burning_bridges(G, rng, match):
    return crossing(G, match, LockState.OPEN, OpenMode.BISTABLE, C, guarded=True)


def parkour(G, rng, match):
    return crossing(G, match, LockState.CLOSED, OpenMode.STABLE, R, success_access=OPTIONAL)


def juggling_act(G, rng, match):
    return crossing(G, match, LockState.OPEN, OpenMode.STABLE, R, success_access=OPTIONAL, inputs=3)


def timed_offering(G, rng, match):
    return crossing(G, match, LockState.CLOSED, OpenMode.STABLE, C, refill='fail')


def race_the_fuel(G, rng, match):
    return crossing(G, match, LockState.OPEN, OpenMode.STABLE, C, refill='area')


@dataclass(frozen=True)
class Production:
    name: str
    number: str
    role: str
    description: str
    pattern: nx.DiGraph
    build: Callable
    requires: Callable = None  # extra check on a match, beyond the pattern
    rare: Callable = None  # marks matches to use only with RARE_CHANCE

    def apply(self, G: nx.DiGraph, rng: Random, allow_rare: bool | None = None) -> bool:
        """Apply to one match picked with rng; False when nothing matches.

        allow_rare settles whether rare matches count; by default rng decides.
        """
        matches = [{pattern_node: node for node, pattern_node in match.items()}
                   for match in find_isomorphisms(G, self.pattern)]
        matches = [match for match in matches if 'area' not in match or not G.nodes[match['area']].get('bait')]
        if self.requires:
            matches = [match for match in matches if self.requires(G, match)]
        rare = [match for match in matches if self.rare and self.rare(G, match)]
        if rare and not (rng.random() < RARE_CHANCE if allow_rare is None else allow_rare):
            matches = [match for match in matches if match not in rare]
        if not matches:
            return False
        self.build(G, rng, rng.choice(matches))
        return True


def no_passage_behind(G, match):
    behind = match['behind']
    return (not any(G.edges[behind, other]['mode'] == 'secret' for other in G.successors(behind))
            and not any(G.nodes[lock].get('bypass') for lock in G.predecessors(behind)))


def not_disarmed(G, match):
    return not any(G.nodes[key].get('disarms') for key in G.nodes[match['lock']]['keys'])


def leads_to_fail_area(G, match):
    return G.nodes[match['behind']].get('outcome') == 'fail'


def beside_a_key(G, match):
    """The area holds an ordinary key of another lock, so a trap key there is never all the player finds."""
    keys = [G.nodes[key] for key in G.nodes[match['area']]['keys']]
    return any(key['key_type'] != CLUE and not key.get('trap') for key in keys)


def is_tripwire_trigger(G, match):
    lock = G.nodes[G.nodes[match['key']]['lock']]
    return (lock['logic_gate'], lock['lock_state'], lock['open_mode']) == (LogicGate.NOR, LockState.OPEN,
                                                                          OpenMode.BISTABLE)


def both(first, second):
    return lambda G, match: first(G, match) and second(G, match)


def area_access(G, match):
    return G.nodes[match['area']]['access_mode']


def has_primary_key(G, match):
    return primary_key(G, match['lock']) is not None


def can_take_a_key(G, match):
    """Fewer than 3 keys, not counting one that disarms the lock or a spare that makes up for a spent input: neither is
    an input of its gate."""
    inputs = [key for key in G.nodes[match['lock']]['keys']
              if not G.nodes[key].get('disarms') and G.nodes[key]['key_type'] != SPARE]
    return len(inputs) < 3 and has_primary_key(G, match)


PRODUCTION_LIST = [
    Production('P1a', '1', 'spread', 'Chest: a new AND lock with one consumable key, in front of a new empty area',
               ANY_AREA, chest),
    Production('P1b', '1', 'spread', 'Chest: put an existing closed lock behind a new AND lock',
               MOVABLE_LOCK, chest),
    Production('P1c', '1', 'spread', 'Chest: put an existing key behind a new AND lock', AREA_KEY, chest),
    Production('P1m', '1', 'filler', 'Trapped chest: put a Tripwire trigger inside a chest, with a clue; opening the '
               'chest sets the trigger off', TRIGGER_KEY, trapped_chest, both(is_tripwire_trigger, beside_a_key)),
    Production('P2a', '2', 'filler', 'Gate: a stable OR lock with a reusable key on each side, new area',
               ANY_AREA, gate),
    Production('P2b', '2', 'filler', 'Gate: put an existing closed lock behind a gate', MOVABLE_LOCK, gate),
    Production('P2c', '2', 'filler', 'Gate: put an existing key behind a gate', AREA_KEY, gate),
    Production('P2d', '2', 'filler', 'Gate: move a secret passage entrance behind a gate', SAFE_AREA_PASSAGE,
               gate),
    Production('P3a', '3', 'filler', 'Decision: an OR lock with a clue and a consumable key (two in required content), '
               'new area', ANY_AREA, decision),
    Production('P3b', '3', 'filler', 'Decision: put an existing closed lock behind a decision',
               MOVABLE_LOCK, decision),
    Production('P3c', '3', 'filler', 'Decision: put an existing key behind a decision', AREA_KEY, decision),
    Production('P3d', '3', 'filler', 'Decision: move a secret passage entrance behind a decision',
               SAFE_AREA_PASSAGE, decision),
    Production('P4', '4', 'filler', 'Ambush: an open XOR lock whose consumable key lies in the ambush area',
               SAFE_AREA, ambush),
    Production('P4d', '4', 'filler', 'Ambush: move a secret passage entrance into a new ambush area',
               SAFE_AREA_PASSAGE, ambush),
    Production('P5', '5', 'filler', 'Tripwire: an open failable NOR lock with a trap key beside another key; '
               'the area behind returns to the area before it', SAFE_AREA, tripwire, beside_a_key),
    Production('P6', '6', 'filler', 'Tool assist: a failable stable OR lock with a consumable key in front and a spare behind',
               SAFE_AREA, tool_assist),
    Production('P7a', '7a', 'objective', 'Sequence lock: the goal moves behind a failable lock with a trap key, '
               'into its success area; the fail area leads there too, the long way', SAFE_AREA_WITH_GOAL,
               sequence_lock),
    Production('P7ao', '7a', 'filler', 'Sequence lock in optional content: failing loses the success area; both areas have a '
               'one-way back to the area before the lock', SAFE_AREA,
               optional_sequence_lock),
    Production('P7b', '7b', 'filler', 'Gambit: one failable lock in front of two equal areas, one opens for good',
               SAFE_AREA, gambit),
    Production('P7c', '7c', 'filler', 'Death trap: a failable NOR lock with a trap key beside another key and a clue, '
               'in front of a success area and a fail area that returns to the area before it', SAFE_AREA, death_trap,
               beside_a_key),
    Production('P12a', '12a', 'objective', 'Quick choice: the goal moves behind a choice of two that can be retried: a '
               'wrong pick drops into a fail area that returns', SAFE_AREA_WITH_GOAL, quick_choice),
    Production('P12b', '12b', 'objective', 'Cipher: the goal moves behind a choice of two made once; the fail area '
               'leads there too, the long way', SAFE_AREA_WITH_GOAL, cipher),
    Production('P13', '13', 'filler', 'Advanced puzzle: a closed bistable AND lock with two reusable inputs, new area',
               SAFE_AREA, advanced_puzzle),
    Production('P14', '14', 'filler', 'Borrowed support: an open bistable AND shortcut held by two reusable supports, with a longer way beside it',
               SAFE_AREA, borrowed_support),
    Production('P15', '15', 'filler', 'Legendary quest: a failable AND lock with reusable pieces and a fake one, in '
               'front of a success and a fail area', SAFE_AREA, legendary_quest),
    Production('P16', '16', 'filler', 'Fragile balance: an open failable bistable AND lock with reusable supports, in '
               'front of a success and a fail area', SAFE_AREA, fragile_balance),
    Production('P17', '17', 'filler', 'Broken cycle: a closed stable AND lock with two reusable links, the way shuts '
               'again behind', SAFE_AREA, broken_cycle),
    Production('P18', '18', 'filler', 'Maintained passage: an open stable AND shortcut kept by two reusable inputs, with a longer way beside it',
               SAFE_AREA, maintained_passage),
    Production('P19', '19', 'filler', 'Parkour: a failable closed stable AND lock with reusable triggers; both areas '
               'lead back', SAFE_AREA, parkour),
    Production('P19t', '19', 'filler', 'Parkour, timed: the lock and its inputs are anchored, so no production separates them',
               SAFE_AREA, timed(parkour)),
    Production('P20', '20', 'filler', 'Juggling act: a failable open stable AND lock with reusable inputs; both '
               'areas lead back', SAFE_AREA, juggling_act),
    Production('P20t', '20', 'filler', 'Juggling act, timed: the lock and its inputs are anchored, so no production separates them',
               SAFE_AREA, timed(juggling_act)),
    Production('P21', '21', 'filler', 'Toll path: an open bistable AND shortcut paid with two consumables, with a longer way beside it',
               SAFE_AREA, toll_path),
    Production('P22', '22', 'filler', 'Burning bridges: an open failable bistable AND lock with consumable inputs '
               'beside it; failing loses the success area', SAFE_AREA, burning_bridges),
    Production('P22t', '22', 'filler', 'Burning bridges, timed: the lock and its inputs are anchored, so no production separates them',
               SAFE_AREA, timed(burning_bridges)),
    Production('P23', '23', 'filler', 'Recharge lock: a closed stable AND lock with two consumables; it shuts again '
               'behind', SAFE_AREA, recharge_lock),
    Production('P24', '24', 'filler', 'Ebbing passage: an open stable AND shortcut fed with consumables, with a refill '
               'behind it and a longer way beside it', SAFE_AREA, ebbing_passage),
    Production('P24t', '24', 'filler', 'Ebbing passage, timed: the lock and its inputs are anchored, so no production separates them',
               SAFE_AREA, timed(ebbing_passage)),
    Production('P25', '25', 'filler', 'Timed offering: a failable closed stable AND lock with consumable offerings and '
               'a refill in the fail area; the window shuts again', SAFE_AREA, timed_offering),
    Production('P25t', '25', 'filler', 'Timed offering, timed: the lock and its inputs are anchored, so no production separates them',
               SAFE_AREA, timed(timed_offering)),
    Production('P26', '26', 'filler', 'Race the fuel: a failable open stable AND lock with consumable fuel and a refill '
               'in the fail area; it shuts again', SAFE_AREA, race_the_fuel),
    Production('P26t', '26', 'filler', 'Race the fuel, timed: the lock and its inputs are anchored, so no production separates them',
               SAFE_AREA, timed(race_the_fuel)),
    Production('P8', '8', 'meta', 'Complexity increase: one more key on a non-OR lock with fewer than 3 keys, not '
               'failable unless its keys are traps', complexity_pattern(), complexity_increase, can_take_a_key),
    Production('P9', '9', 'meta', 'Failure decrease: a secret passage around a failable lock, rarely into a fail area',
               failable_passage_pattern(), failure_decrease, no_passage_behind, leads_to_fail_area),
    Production('P9c', '9', 'meta', 'Failure decrease: a secret passage replaces the tool left on the far side',
               far_spare_pattern(), spare_to_passage, no_passage_behind),
    Production('P9b', '9', 'meta', 'Failure decrease: rarely, a secret passage replaces the one-way back from a fail '
               'area', way_back_pattern(), return_to_passage, rare=leads_to_fail_area),
    Production('P10', '10', 'meta', 'Secret way in: a secret passage becomes a secret lock, hidden key outside and an '
               'ordinary one inside', AREA_PASSAGE, passage_to_secret_lock, can_become_a_secret_way_in),
    Production('P11', '11', 'meta', 'Disarm: a key in a Death trap\'s fail area that disarms the trap',
               death_trap_pattern(), disarm, not_disarmed),
]
PRODUCTIONS = {production.name: production for production in PRODUCTION_LIST}
