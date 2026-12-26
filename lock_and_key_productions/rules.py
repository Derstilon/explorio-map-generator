"""Graph-grammar productions: P1–P9 from productions.md, P10–P16 from the owner's later decisions.

Each production matches a small pattern (an area, an area with a lock, an area
with a key, ...) with find_isomorphisms, picks one match with the seeded RNG
and rewrites the graph around it. Variants a/b/c insert the new lock in front
of a new empty area (a), an existing closed lock (b) or an existing key (c).
Fillers also have a variant d: it moves the entrance of a secret passage from
the matched area behind the new lock, which is `skippable`: the passage's far end
is reachable without opening it, so it is OPTIONAL and gets no more keys or clues, and the area behind it is FAILABLE:
nothing needed is ever built there. A passage never moves out of a failable area, or behind a failable lock, so
Death trap has no variant d.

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
can lose access to or skip past; on a lock, that the lock itself can be failed. Only P5, P6
and P7 build failable locks. An ordinary lock in failable content (a chest in a
failable area) is OPTIONAL and keeps its archetype.

Edge modes besides `access` and `unlocks`: `returns` (a one-way way back from one area to another) and `secret` (a
secret passage, added in both directions). A passage is found from inside: `found_from` names the area it is found in,
so from outside it is no help to a player who was never there. `secret_from` says from which side it is secret:
`outside` (the side away from `found_from`) or `both`, by chance (BOTH_SIDES_CHANCE); never `both` in a fail area
without a one-way way back, which the passage is the way out of. `returns` and `secret` edges are tagged `permanent`
when the lock they lead around is temporary, so nothing left behind it is ever cut off. The two may look alike; a
one-way way back is used once (its entrance opens, crumbles and shuts). Where a one-way way back already leads out, a
passage adds only the hidden way in: the way out stays visible.

A `bypass` lock is a second way past something. It is an addition, not an archetype of its own. After a failed lock it
leads from the fail area to the success area, with a key on each side, and that fail area is tagged `costly`: content has
to make the long way visibly worse. The lock and its key in the fail area are `guarded`, so the long way has a price
already. P10 puts one in place of a secret passage, with its only key behind it.

P11 puts a key in a Death trap's fail area that `disarms` the trap: a consolation for falling.

A failable lock that shuts again and has reusable keys (Death trap, Quick choice) leaves no one behind it: both its
areas have a one-way way back.

P13 turns a key, wherever it lies, into a note in its place telling that it was already used (`intent`: `spent`). Only on
a closed, permanent AND or OR lock that cannot be failed; the lock opens when it needs no other key. The lock keeps its
archetype and takes no more keys, and the note is `anchored`: it stays where the key was.

A skip is a way past locks: a side lock with one reusable key, added without moving anything. It is never needed and
nothing is lost by taking it. Its lock, key and two access edges share an `intent` and the lock's id in `skip`; lock and
key are `anchored`. P14 puts a guarded one (`bypass`) past two closed locks in a row that cannot be failed.
P15 puts one (`return`) beside a lock that is costly to pass again, with its key behind that lock; once opened it stays
open both ways.
P16 leads from a deep area back to a hub at least three locks above it (`drop`), its key in the deep area. By the seed it
either stays open both ways or is `one_way`: the side lock stands in the deep area and opens to the hub. One-way only
where the player can get down again: every lock on the way stays open or uses up no key, and no area is a fail area.

An `intent` tells later layers why a node is there. It is set on its node or edge alone and never spreads.

Required content gets a choice of two (P12a, P12b) only where a wrong pick cannot lose the goal: it can be retried, or
the fail area leads on. Such a lock and its right key are `anchored`: no production moves them apart.

Keys: `trap` marks an input that triggers the lock's fail state when used. On a NOR lock every primary key is a trap; other
locks have an ordinary key too. A trap key never lies in an area without an ordinary key: its area has to hold one for
another lock when it is added (beside_a_key), and whatever moves a key away leaves a new one there.

`guarded` marks a danger around getting a key, or around a lock. Pick your poison's consumable keys, Ambush's key, and
the lock and key on the long way from a fail area are guarded, which is their price. Nothing guarded is put behind
another lock.

P1m puts a chest around a Tripwire's trigger: the chest is `trapped`, so opening it (with a key of its own, needed for
nothing else) sets the trigger off. It always comes with a clue, and it is never moved. The area inside the chest is
`bait`: no production builds in it, so nothing the player needs is ever in there, and it may hold a trap key alone.

Rare matches: a secret passage into a fail area is unusual, so P9 uses such a match only with RARE_CHANCE.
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
# chance that a secret passage is secret from both sides
BOTH_SIDES_CHANCE = 0.25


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
    area, lock, _, _ = lock_in_front(G, match, LogicGate.AND, LockState.CLOSED, OpenMode.PERMANENT)
    Key.add_new_key(G, C, PRIMARY, lock, area)


def trapped_chest(G, rng, match):
    """A chest around a trap key: opening the chest sets the trigger off."""
    area, lock, behind, _ = lock_in_front(G, match, LogicGate.AND, LockState.CLOSED, OpenMode.PERMANENT)
    G.nodes[lock]['trapped'] = True
    G.nodes[lock]['anchored'] = True  # the chest stays by the clue and the key to it
    G.nodes[behind]['bait'] = True
    # nobody has to open this chest, wherever it stands
    Key.add_new_key(G, C, PRIMARY, lock, area, OPTIONAL)
    G.nodes[Key.add_new_key(G, R, CLUE, lock, area, OPTIONAL)]['anchored'] = True


def gate(G, rng, match):
    area, lock, behind, _ = lock_in_front(G, match, LogicGate.OR, LockState.CLOSED, OpenMode.TEMPORARY)
    Key.add_new_key(G, R, PRIMARY, lock, area)
    Key.add_new_key(G, R, PRIMARY, lock, behind)


def decision(G, rng, match):
    area, lock, _, _ = lock_in_front(G, match, LogicGate.OR, LockState.CLOSED, OpenMode.PERMANENT)
    Key.add_new_key(G, R, CLUE, lock, area)
    choices = 2 if G.nodes[lock]['access_mode'] == REQUIRED else 1  # where the player has to pass, there is a choice
    for _ in range(choices):
        G.nodes[Key.add_new_key(G, C, PRIMARY, lock, area)]['guarded'] = True


def ambush(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.XOR, LockState.OPEN, OpenMode.TEMPORARY, OPTIONAL)
    behind = Access.add_new_access(G, lock, OPTIONAL)
    move_passage_entrance(G, match, behind)
    # this key reopens the way after the fight; what holds it open on entry and shuts it is not part of the graph
    G.nodes[Key.add_new_key(G, C, PRIMARY, lock, behind)]['guarded'] = True


def tripwire(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.NOR, LockState.OPEN, OpenMode.PERMANENT, FAILABLE)
    behind = Access.add_new_access(G, lock, FAILABLE)
    add_trap_key(G, C, lock, area, OPTIONAL)
    add_return(G, behind, area)


def tool_assist(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.OR, LockState.CLOSED, OpenMode.TEMPORARY, FAILABLE)
    behind = Access.add_new_access(G, lock, FAILABLE)
    Key.add_new_key(G, C, PRIMARY, lock, area, OPTIONAL)
    Key.add_new_key(G, C, SPARE, lock, behind)  # the way back


def two_outcomes(G, area, lock, first: tuple, second: tuple) -> list:
    """Open two areas behind one lock: each tuple is (outcome, access mode). Returns the new areas in that order."""
    areas = []
    for outcome, access in (first, second):
        behind = Access.add_new_access(G, lock, access)
        G.nodes[behind]['outcome'] = outcome
        areas.append(behind)
    return areas


def permanence(G, behind) -> dict:
    """Edge attributes of a way out of the area behind a lock: `permanent` when the lock can shut again."""
    locks = [lock for lock in G.predecessors(behind) if G.nodes[lock]['type'] == 'lock']
    return {'permanent': True} if any(G.nodes[lock]['open_mode'] == OpenMode.TEMPORARY for lock in locks) else {}


def add_return(G, behind, area):
    G.add_edge(behind, area, mode='returns', **permanence(G, behind))


def add_ways_back(G, rng, area, fail, success):
    """A way back from both areas behind a lock in `area`. The success area's leads there too or, picked with rng,
    to the fail area and on from there."""
    add_return(G, fail, area)
    add_return(G, success, rng.choice((fail, area)))


def add_secret_passage(G, rng, area, behind):
    """A secret passage both ways; the edge from `area` is its entrance.

    Where a one-way way back already leads from `behind` to `area`, it stays as the way out and only the entrance is
    added. A passage never moves out of a failable area or behind a failable lock.
    """
    only_way_out = (G.nodes[behind].get('outcome') == 'fail'
                    and not any(mode == 'returns' for _, _, mode in G.out_edges(behind, data='mode')))
    secret_from = 'both' if not only_way_out and rng.random() < BOTH_SIDES_CHANCE else 'outside'
    shared = {'mode': 'secret', 'found_from': behind, 'secret_from': secret_from, **permanence(G, behind)}
    G.add_edge(area, behind, entrance=True, **shared)
    if not G.has_edge(behind, area):
        G.add_edge(behind, area, entrance=False, **shared)


def move_passage_entrance(G, match, new_area):
    """Variant d: rebind the matched passage's entrance from the matched area to new_area."""
    if 'exit' not in match:
        return
    # the passage's far end is reachable without the lock it moves behind: nothing needed may depend on opening it
    for lock in G.predecessors(new_area):
        G.nodes[lock].update(skippable=True, access_mode=OPTIONAL)
    G.nodes[new_area]['access_mode'] = FAILABLE
    area, exit_area = match['area'], match['exit']
    forward, backward = dict(G.edges[area, exit_area]), dict(G.edges[exit_area, area])
    G.remove_edges_from([(area, exit_area), (exit_area, area)])
    G.add_edge(new_area, exit_area, **forward)
    G.add_edge(exit_area, new_area, **backward)


def passage_pattern(**area_conditions) -> nx.DiGraph:
    """An area holding the entrance of a secret passage, and the area the passage leads to.

    Not a passage to a fail area: it can be the only way out, which must not end up behind another lock. A way in
    beside a one-way way back has no edge back, so it does not match.
    """
    pattern = area_pattern(**area_conditions)
    pattern.add_node('exit', type='access', outcome=lambda outcome: outcome != 'fail')
    pattern.add_edge('area', 'exit', mode='secret', entrance=True)
    pattern.add_edge('exit', 'area', mode='secret')
    return pattern


AREA_PASSAGE = passage_pattern()
SAFE_AREA_PASSAGE = passage_pattern(access_mode=not_failable)


def add_sequence_lock(G, area, success_access, key_access) -> tuple:
    """An AND lock with a trap key in front of a fail area and a success area. Returns (fail, success)."""
    lock = add_lock(G, area, LogicGate.AND, LockState.CLOSED, OpenMode.PERMANENT, FAILABLE)
    Key.add_new_key(G, C, PRIMARY, lock, area, key_access)
    add_trap_key(G, C, lock, area, key_access)
    return tuple(two_outcomes(G, area, lock, ('fail', FAILABLE), ('success', success_access)))


def add_bypass(G, outer, inner, *key_areas):
    """A second way from `outer` to `inner`, through a lock with a key in each of key_areas."""
    lock = add_lock(G, outer, LogicGate.OR, LockState.CLOSED, OpenMode.PERMANENT, OPTIONAL)
    G.nodes[lock]['bypass'] = True
    G.add_edge(lock, inner, mode='access', weight=.5)
    for side in key_areas:
        Key.add_new_key(G, R, PRIMARY, lock, side)
    Access.recompute_depths(G)
    return lock


def add_skip(G, intent, outer, inner, key_area) -> str:
    """A way past locks from `outer` to `inner`, through a side lock whose only key lies in key_area."""
    lock = add_bypass(G, outer, inner, key_area)
    [key] = G.nodes[lock]['keys']
    for data in (G.nodes[lock], G.nodes[key], G.edges[outer, lock], G.edges[lock, inner]):
        data.update(intent=intent, skip=lock)
    G.nodes[lock]['anchored'] = G.nodes[key]['anchored'] = True
    return lock


def steps_back(G, area) -> list:
    """The locks passed on the way to an area, nearest first: (lock, area behind it, area it stands in)."""
    steps = []
    while True:
        [lock] = [p for p in G.predecessors(area) if G.nodes[p]['type'] == 'lock' and not G.nodes[p].get('bypass')]
        fronts = [p for p in G.predecessors(lock) if G.nodes[p]['type'] == 'access']
        if not fronts:  # the entrance
            return steps
        steps.append((lock, area, fronts[0]))
        area = fronts[0]


def skip_leads_to(G, area) -> bool:
    return any(G.nodes[lock].get('bypass') for lock in G.predecessors(area))


def two_locks_in_a_row(G, match):
    """Both closed and not failable, so that no choice or risk is got around. A trapped chest has nothing to skip to."""
    far = match['area']
    steps = steps_back(G, far)[:2]
    return (len(steps) == 2
            and all(G.nodes[lock]['lock_state'] == LockState.CLOSED and G.nodes[lock]['access_mode'] != FAILABLE
                    and not G.nodes[lock].get('trapped') for lock, _, _ in steps)
            and not skip_leads_to(G, far) and not G.has_edge(steps[1][2], far))


def two_lock_bypass(G, rng, match):
    far = match['area']
    near = steps_back(G, far)[1][2]
    lock = add_skip(G, 'bypass', near, far, near)
    [key] = G.nodes[lock]['keys']
    G.nodes[lock]['guarded'] = G.nodes[key]['guarded'] = True


def costly_to_pass_again(G, lock, front) -> bool:
    """It shuts again, a key is used up, or a key has to be fetched from another area."""
    inputs = [key for key in G.nodes[lock]['keys']
              if G.nodes[key]['key_type'] != CLUE and not G.nodes[key].get('trap') and not G.nodes[key].get('disarms')]
    return (G.nodes[lock]['open_mode'] == OpenMode.TEMPORARY
            or any(G.nodes[key]['reusability'] == C or key not in G.nodes[front]['keys'] for key in inputs))


def worth_a_shortcut(G, match):
    """Behind a costly lock, with no other way in yet. Not a fail area, which nobody wants to get back to, nor the
    inside of a trapped chest."""
    steps = steps_back(G, match['area'])
    if not steps:
        return False
    lock, behind, front = steps[0]
    return (costly_to_pass_again(G, lock, front) and G.nodes[behind].get('outcome') != 'fail'
            and not G.nodes[lock].get('trapped') and not skip_leads_to(G, behind) and not G.has_edge(front, behind))


def return_shortcut(G, rng, match):
    behind = match['area']
    add_skip(G, 'return', steps_back(G, behind)[0][2], behind, behind)


def drop_hub(G, deep):
    """The earliest hub (an area with two or more locks, not a fail area) at least three locks above `deep`, and whether
    the player can get from it down to `deep` again. None without such a hub."""
    steps = steps_back(G, deep)
    hubs = [(passed, front) for passed, (_, _, front) in enumerate(steps, start=1)
            if passed >= 3 and G.nodes[front].get('outcome') != 'fail'
            and sum(not G.nodes[lock].get('bypass') for lock in G.nodes[front]['locks']) >= 2]
    if not hubs:
        return None
    passed, hub = hubs[-1]
    again = all(G.nodes[behind].get('outcome') != 'fail'
                and (G.nodes[lock]['open_mode'] == OpenMode.PERMANENT
                     or not any(G.nodes[key]['reusability'] == C and G.nodes[key]['key_type'] != CLUE
                                and not G.nodes[key].get('trap') for key in G.nodes[lock]['keys']))
                for lock, behind, _ in steps[:passed])
    return hub, again


def worth_a_drop(G, match):
    """Deep enough, with no skip in or out of the area yet. Not from a fail area, which a way open both ways would lead
    back into."""
    deep = match['area']
    found = drop_hub(G, deep)
    return (found is not None and G.nodes[deep].get('outcome') != 'fail' and not skip_leads_to(G, deep)
            and not G.has_edge(found[0], deep)
            and not any(G.nodes[lock].get('bypass') for lock in G.nodes[deep]['locks']))


def far_end_drop(G, rng, match):
    deep = match['area']
    hub, again = drop_hub(G, deep)
    if again and rng.random() < .5:
        G.nodes[add_skip(G, 'drop', deep, hub, deep)]['one_way'] = True
    else:
        add_skip(G, 'drop', hub, deep, deep)


def add_long_way(G, fail, success):
    """From a fail area on to the success area, at a cost."""
    G.nodes[fail]['costly'] = True
    lock = add_bypass(G, fail, success, fail, success)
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
    """Nothing the player needs lies behind it, so failing loses the success area. One-way ways back lead from the
    success area to the fail area, and from there to the area before the lock."""
    area = match['area']
    fail, success = add_sequence_lock(G, area, FAILABLE, OPTIONAL)
    add_return(G, success, fail)
    add_return(G, fail, area)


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
    fail, success = add_choice_of_two(G, area, OpenMode.TEMPORARY, R)
    move(G, match['goal'], area, success)
    add_ways_back(G, rng, area, fail, success)


def cipher(G, rng, match):
    """A wrong pick seals the lock for good, and the fail area leads on to the success area the long way."""
    area = match['area']
    fail, success = add_choice_of_two(G, area, OpenMode.PERMANENT, C)
    [lock] = G.predecessors(success)
    G.nodes[Key.add_new_key(G, R, CLUE, lock, area, OPTIONAL)]['anchored'] = True  # one attempt, so no blind pick
    move(G, match['goal'], area, success)
    add_long_way(G, fail, success)


def gambit(G, rng, match):
    area = match['area']
    access = G.nodes[area]['access_mode']
    lock = add_lock(G, area, LogicGate.OR, LockState.CLOSED, OpenMode.PERMANENT, FAILABLE)
    Key.add_new_key(G, C, PRIMARY, lock, area, access)
    Key.add_new_key(G, C, SPARE, lock, area, access)
    two_outcomes(G, area, lock, ('choice', FAILABLE), ('choice', FAILABLE))


def death_trap(G, rng, match):
    area = match['area']
    lock = add_lock(G, area, LogicGate.NOR, LockState.CLOSED, OpenMode.TEMPORARY, FAILABLE)
    add_trap_key(G, R, lock, area, OPTIONAL)
    Key.add_new_key(G, R, CLUE, lock, area, OPTIONAL)
    success, fail = two_outcomes(G, area, lock, ('success', OPTIONAL), ('fail', FAILABLE))
    # failing forces the player in, so there has to be a way out to retry
    add_ways_back(G, rng, area, fail, success)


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
    Key.add_new_key(G, usage, key_type, lock, match['area'], content_access(G, match['area'], lock))


def failure_decrease(G, rng, match):
    add_secret_passage(G, rng, match['area'], match['behind'])


def passage_to_lock(G, rng, match):
    """The secret passage becomes a lock opened from behind it: a way back that stays, once the player has been there."""
    area, behind = match['area'], match['exit']
    G.remove_edges_from([(area, behind), (behind, area)])
    add_bypass(G, area, behind, behind)


def disarm(G, rng, match):
    fail = match['behind']
    key = Key.add_new_key(G, R, SPARE, match['lock'], fail)
    G.nodes[key]['disarms'] = True


def can_be_spent(G, match):
    """A closed permanent AND or OR lock that cannot be failed, with no key spent yet, and an area not left with trap
    keys alone. An OR lock must have no other working key: opened, it would leave that key without a use.
    """
    lock = G.nodes[G.nodes[match['key']]['lock']]
    others = [G.nodes[key] for key in G.nodes[match['area']]['keys'] if key != match['key']]
    alternatives = [key for key in lock['keys'] if key != match['key'] and G.nodes[key]['key_type'] != CLUE]
    return (lock['logic_gate'] in (LogicGate.AND, LogicGate.OR) and lock['lock_state'] == LockState.CLOSED
            and lock['open_mode'] == OpenMode.PERMANENT and lock['access_mode'] != FAILABLE
            and not lock.get('trapped') and not lock.get('bypass')
            and not Lock.is_spent(G, G.nodes[match['key']]['lock'])
            and not (lock['logic_gate'] == LogicGate.OR and alternatives)
            and (not any(key.get('trap') for key in others)
                 or any(key['key_type'] != CLUE and not key.get('trap') for key in others)))


def spend_key(G, rng, match):
    key = G.nodes[match['key']]
    lock = G.nodes[key['lock']]
    key.update(key_type=CLUE, intent='spent', anchored=True)
    key.pop('guarded', None)  # nothing is left to get
    if lock['logic_gate'] == LogicGate.OR or all(G.nodes[other]['key_type'] == CLUE for other in lock['keys']):
        lock['lock_state'] = LockState.OPEN


def complexity_pattern() -> nx.DiGraph:
    """A lock in an area that can take one more key: not OR, not the entrance, not skippable, and not failable unless
    it is a NOR lock, whose keys are all traps.

    The production also needs the lock to have a primary key, no spent one and fewer than 3 inputs (can_take_a_key).
    """
    def fits(data):
        return (data['logic_gate'] != LogicGate.OR
                and (data['access_mode'] != FAILABLE or data['logic_gate'] == LogicGate.NOR)
                and data['open_mode'] != OpenMode.DUNGEON and not data.get('trapped') and not data.get('skippable'))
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


@dataclass(frozen=True)
class Production:
    name: str
    number: str
    role: str
    description: str
    pattern: nx.DiGraph | tuple  # a tuple holds alternatives: a match of any of them counts
    build: Callable
    requires: Callable = None  # extra check on a match, beyond the pattern
    rare: Callable = None  # marks matches to use only with RARE_CHANCE

    def apply(self, G: nx.DiGraph, rng: Random, allow_rare: bool | None = None) -> bool:
        """Apply to one match picked with rng; False when nothing matches.

        allow_rare settles whether rare matches count; by default rng decides.
        """
        patterns = self.pattern if isinstance(self.pattern, tuple) else (self.pattern,)
        matches = [{pattern_node: node for node, pattern_node in match.items()}
                   for pattern in patterns for match in find_isomorphisms(G, pattern)]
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


def can_take_a_passage(G, match):
    """No passage behind yet. A fail area with a one-way way back takes one only along that way, so not when its lock has
    moved away from the area the way leads to."""
    behind = match['behind']
    if (G.nodes[behind].get('outcome') == 'fail'
            and any(mode == 'returns' for _, _, mode in G.out_edges(behind, data='mode'))):
        # a match with the lock in it has no way back to its area; one without it must still find the lock there
        if 'lock' in match or not any(G.has_edge(match['area'], lock) for lock in G.predecessors(behind)):
            return False
    return no_passage_behind(G, match)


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
                                                                          OpenMode.PERMANENT)


def both(first, second):
    return lambda G, match: first(G, match) and second(G, match)


def area_access(G, match):
    return G.nodes[match['area']]['access_mode']


def has_primary_key(G, match):
    return primary_key(G, match['lock']) is not None


def can_take_a_key(G, match):
    """Fewer than 3 keys, not counting one that disarms the lock: that one is no input of its gate. A lock with a
    spent key takes no more."""
    inputs = [key for key in G.nodes[match['lock']]['keys'] if not G.nodes[key].get('disarms')]
    return len(inputs) < 3 and has_primary_key(G, match) and not Lock.is_spent(G, match['lock'])


PRODUCTION_LIST = [
    Production('P1a', '1', 'spread', 'Chest: a new AND lock with one consumable key, in front of a new empty area',
               ANY_AREA, chest),
    Production('P1b', '1', 'spread', 'Chest: put an existing closed lock behind a new AND lock',
               MOVABLE_LOCK, chest),
    Production('P1c', '1', 'spread', 'Chest: put an existing key behind a new AND lock', AREA_KEY, chest),
    Production('P1m', '1', 'filler', 'Trapped chest: put a Tripwire trigger inside a chest, with a clue; opening the '
               'chest sets the trigger off', TRIGGER_KEY, trapped_chest, both(is_tripwire_trigger, beside_a_key)),
    Production('P2a', '2', 'filler', 'Gate: a temporary OR lock with a reusable key on each side, new area',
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
    Production('P6', '6', 'filler', 'Tool assist: a failable temporary OR lock with a consumable key in front and a spare behind',
               SAFE_AREA, tool_assist),
    Production('P7a', '7a', 'objective', 'Sequence lock: the goal moves behind a failable lock with a trap key, '
               'into its success area; the fail area leads there too, the long way', SAFE_AREA_WITH_GOAL,
               sequence_lock),
    Production('P7ao', '7a', 'filler', 'Sequence lock in optional content: failing loses the success area; one-way '
               'ways back lead from it through the fail area to the area before the lock', SAFE_AREA,
               optional_sequence_lock),
    Production('P7b', '7b', 'filler', 'Gambit: one failable lock in front of two equal areas, one opens for good',
               SAFE_AREA, gambit),
    Production('P7c', '7c', 'filler', 'Death trap: a failable NOR lock with a trap key beside another key and a clue, '
               'in front of a success area and a fail area, both with a way back', SAFE_AREA, death_trap,
               beside_a_key),
    Production('P12a', '12a', 'objective', 'Quick choice: the goal moves behind a choice of two that can be retried: a '
               'wrong pick drops into a fail area; both areas have a way back', SAFE_AREA_WITH_GOAL, quick_choice),
    Production('P12b', '12b', 'objective', 'Cipher: the goal moves behind a choice of two made once; the fail area '
               'leads there too, the long way', SAFE_AREA_WITH_GOAL, cipher),
    Production('P8', '8', 'meta', 'Complexity increase: one more key on a non-OR lock with fewer than 3 keys, not '
               'failable unless its keys are traps', complexity_pattern(), complexity_increase, can_take_a_key),
    Production('P9', '9', 'meta', 'Failure decrease: a secret passage around a failable lock, rarely into a fail area',
               (failable_passage_pattern(), way_back_pattern()), failure_decrease, can_take_a_passage,
               leads_to_fail_area),
    Production('P10', '10', 'meta', 'Side lock: a secret passage becomes a lock whose only key lies behind it',
               AREA_PASSAGE, passage_to_lock),
    Production('P11', '11', 'meta', 'Disarm: a key in a Death trap\'s fail area that disarms the trap',
               death_trap_pattern(), disarm, not_disarmed),
    Production('P13', '13', 'meta', 'Spent key: a key of a permanent AND or OR lock becomes a note telling it was '
               'already used; a lock that needs no other key is open', area_with('key', key_type=PRIMARY, trap=lambda trap: not trap),
               spend_key, can_be_spent),
    Production('P14', '14', 'meta', 'Two-lock bypass: a guarded side lock with a guarded key leads past two closed locks '
               'in a row', ANY_AREA, two_lock_bypass, two_locks_in_a_row),
    Production('P15', '15', 'meta', 'Return shortcut: a key behind a lock that is costly to pass again opens a side lock '
               'that stays open', ANY_AREA, return_shortcut, worth_a_shortcut),
    Production('P16', '16', 'meta', 'Far-end drop: a side lock opened from a deep area leads back to an early hub, one way '
               'or for good', ANY_AREA, far_end_drop, worth_a_drop),
]
PRODUCTIONS = {production.name: production for production in PRODUCTION_LIST}
