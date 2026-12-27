---
type: concept
title: "AND gate archetype plan"
created: 2026-12-27
updated: 2026-12-27
status: developing
tags:
  - concept
  - lock-and-key
  - graph-grammar
complexity: intermediate
domain: procedural-generation
related:
  - "[[wiki/entities/puzzle-archetype-matrix|Puzzle archetype matrix]]"
  - "[[wiki/concepts/lock-complexities|Lock complexities]]"
  - "[[wiki/concepts/lock-logic-gates|Lock logic gates]]"
  - "[[wiki/entities/production-catalogue|Production catalogue]]"
---

# AND gate archetype plan

Navigation: [[wiki/maps/explorio-knowledge-map|Knowledge map]]

Tracked in issue #33. Before it, only Locked Chest (P1) and Sequence Lock (P7a) of the 16 AND cells had a production.
All 14 others now have one (P13 to P26) and an entry in `data/archetypes.yaml`; their status stays `named` or
`proposed` until the owner confirms them. The text below is the reasoning behind the entries.

## Decisions of 2026-12-27

- Open mode is renamed: Permanent is **bistable** (holds either state once changed), Temporary is **stable** (rests in
  its starting state and returns to it when its keys stop being active). A third value, *cycling*, is not added: it is
  a concrete result of a stable lock, for example a key that speeds up the opening cycle. Adding it would make the
  matrix 144 cells.
- No archetype is dropped. Every cell keeps its own entry; an idea that fits another cell better moves there.
- Keys stay abstract: a speed-up item is a key, and waiting is never a way to pass.
Gates model reachability only; timers, speed and "keys nearby" are placement constraints for the room-map step.

## Findings that cut the list

- Maintained Passage and Broken Cycle looked empty under the old names, because nothing in them is temporary. Under
  the new ones they are the stable cells: the way returns to its starting state when an input is undone, which sets
  them apart from Advanced Puzzle and Borrowed Support (bistable).
- Retrieving fallen keys to reactivate a bridge makes the lock reactivatable, which is stable, not bistable.
  That idea fits Juggling Act (reusable, stable, failable, open), not Fragile Balance.
- A fake artifact among a Legendary Quest's pieces is the existing trap key (`add_trap_key`), as in Sequence Lock.
  So it needs no new archetype: Legendary Quest is Sequence Lock with reusable pieces.
- A borrowed key is a complexity, not an archetype: see below. `Key.lock` holds one lock, so a second `unlocks`
  edge needs a check of every reader of that attribute first.

## Paid passages (consumable keys)

- **Toll Path** (open, bistable): a troll on a shortcut. Paying every required payment buys the way for good; killing
  the troll is a second way (the proposed `second-source` complexity), never part of the AND. Refusing closes the
  shortcut, and the longer way remains.
- **Recharge Lock** (closed, stable): the same payment desk with no way to break it, such as a lab magnetophone
  with a troll's face. Each crossing needs a new set. Proposal: one production with a flag for the two.
- Several kinds of payment are several consumable inputs of one lock, shown as separate bowls with a visible tally,
  not as a guarded lock. The troll's guard is a flavour on the node.
- **Timed Offering** (closed, stable, failable): an offering desk that is broken, or reached over a parkour bridge:
  a short window, missing it wastes the offering. It differs from Recharge Lock by being failable.

## Failing structures (consumable, open)

- **Burning Bridges** (open, bistable, failable): the way is being destroyed. Placement constraint: every key lies in
  the lock's own area. One hazard per key, hazards do not spread, so one consumable is enough per hazard. The fail
  area is whatever lies under the lost crossing.
- A flavour without speed: a spreading hazard replaced by a decaying ward, where each key renews one pillar. This
  still needs nearby keys; speed cannot be fully removed, only hidden.
- **Race the Fuel** (open, stable, failable): the item that speeds the crossing is required, and the end of the
  crossing fails (a drop, a collapse). Its graph differs from Burning Bridges by being stable: the lock reopens
  after a refill, so the fail area has a way back.

## Stable starting open

For all four (Maintained Passage, Fuelled Passage, Juggling Act, Race the Fuel): the way starts open, with every input in
place. It shuts when an input is missing or lapses, and only the inputs reopen it: waiting is never a way to pass (a buffer
may close it for a while, and the wait is paid for in content, such as waves that keep arriving). Where the way shuts on
its own, consumables put it back; a spare (refill) makes up for a spent input and is no input of the gate.
**Fuelled Passage** is renamed **Ebbing Passage**: its old name described a lock that is closed when empty.

## Reusable keys

- **Advanced Puzzle**: take concrete puzzles from [[wiki/concepts/environmental-puzzle-variety|environmental puzzle
  variety]].
- **Parkour** (closed, stable, failable): skill and speed. **Juggling Act** (open, stable, failable): several
  traps that send the player to the start; the closed time while they cross counts as its closed state. It also
  takes the fallen keys idea above.
- **Fragile Balance** vs **Borrowed Support** (open, bistable): in both the shortcut is lost for good. Fragile
  Balance is failable (a fail area), Borrowed Support is a loss of a shortcut. Failures not made of holes:
  a flooded vault when a counterweight is lifted, a guardian that wakes when a relic leaves its plinth, a ward
  that breaks when a candle goes out.
- **Borrowed key** (complexity, extend): a new lock asks for the reusable key that holds another lock open.
  Proposal: it always takes a generic reusable key; the more locks with reusable keys exist, the likelier it
  applies. Consumable keys qualify only on a shortcut that can be lost. It builds Borrowed Support from any open,
  bistable, required lock with reusable keys, and overlaps the proposed `shared-key`: the difference is the cost.

## Round 1 of the self review (2026-12-27)

A reviewer found that the 14 cells reduced to four graph shapes, and the owner decided:

- **Active means in place.** An open AND lock starts with every input in place; the gate-case tables of the eight open
  cells were rewritten to the AND reading (none or one active: shut, all active: open).
- **Timed is a flavour, added at random.** Productions `P19t`, `P20t`, `P22t`, `P24t`, `P25t` and `P26t` build the same lock
  as their plain twins, marked `timed`: the lock and every input are `anchored`, so the inputs stay in the lock's area, with no
  other lock between, and no production moves them apart (P8 anchors the keys it adds). The plain twin gives no guarantee.
  The archetype view draws the mark.
- **A shortcut has a longer way.** P14, P18, P21 and P24 add a second route to the same area (a `long_way` bypass lock with
  an ordinary key on each side) whose near key and lock are `guarded`, so losing the shortcut loses only the short way and
  taking the longer one costs something.
- **Retries have a refill.** One spare consumable for each input: P25 in the fail area, P26 as a depot in the lock's own area,
  P24 and P23 behind the lock. A spare is no input of the gate, so P8 still fits Ebbing Passage.
- **Branching locks.** Both outcome areas of a lock lead back to the area in front of it, and the door into the fail area
  carries `negated`: the two doors have opposite states. This changes every production with two outcomes (P7a, P7ao,
  P7b, P7c, P12a, P12b, P15 to P20, P22, P25, P26). P9 now matches only locks whose way back no longer reaches them,
  so a passage into a fail area is P9b's job.

Round 2 added: Maintained Passage gets a way back, Juggling Act three inputs, Burning bridges guarded inputs, Toll Path a
guarded lock, Race the Fuel a depot refill and Recharge Lock refills behind it, so most pairs that were identical now differ in
the graph (Parkour and Juggling Act, Timed Offering and Race the Fuel, Broken Cycle and Recharge Lock, Borrowed Support and
Maintained Passage or Toll Path).

Still open: Borrowed Support's cost is not in the graph and Legendary Quest's fake piece has no clue.

## Not built

- The borrowed-key complexity stays proposed: a key node holds a single `lock`, so a second lock needs a shared-key
  mechanism first.
- The troll's "kill it" way (second source) stays proposed too.
