---
type: concept
title: "AND gate archetype plan"
created: 2026-12-27
updated: 2026-12-27
status: seed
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

Tracked in issue #33. Only Locked Chest (P1) and Sequence Lock (P7a) of the 16 AND cells have a production.
Everything below is a **proposal for the owner**, not a decision: `data/archetypes.yaml` is unchanged.
Gates model reachability only; timers, speed and "keys nearby" are placement constraints for the room-map step.

## Findings that cut the list

- Maintained Passage and Broken Cycle have nothing temporary in them: "works while the keys are in place" is what
  every reusable key already does. Proposal: drop both as separate archetypes, or merge them into Advanced Puzzle
  (closed) and Borrowed Support (open).
- Retrieving fallen keys to reactivate a bridge makes the lock reactivatable, which is Temporary, not Permanent.
  That idea fits Juggling Act (reusable, temporary, failable, open), not Fragile Balance.
- A fake artifact among a Legendary Quest's pieces is the existing trap key (`add_trap_key`), as in Sequence Lock.
  So it needs no new archetype: Legendary Quest is Sequence Lock with reusable pieces.
- A borrowed key is a complexity, not an archetype: see below. `Key.lock` holds one lock, so a second `unlocks`
  edge needs a check of every reader of that attribute first.

## Paid passages (consumable keys)

- **Toll Path** (open, permanent): a troll on a shortcut. Paying every required payment buys the way for good; killing
  the troll is a second way (the proposed `second-source` complexity), never part of the AND. Refusing closes the
  shortcut, and the longer way remains.
- **Recharge Lock** (closed, temporary): the same payment desk with no way to break it, such as a lab magnetophone
  with a troll's face. Each crossing needs a new set. Proposal: one production with a flag for the two.
- Several kinds of payment are several consumable inputs of one lock, shown as separate bowls with a visible tally,
  not as a guarded lock. The troll's guard is a flavour on the node.
- **Timed Offering** (closed, temporary, failable): an offering desk that is broken, or reached over a parkour bridge:
  a short window, missing it wastes the offering. It differs from Recharge Lock by being failable.

## Failing structures (consumable, open)

- **Burning Bridges** (open, permanent, failable): the way is being destroyed. Placement constraint: every key lies in
  the lock's own area. One hazard per key, hazards do not spread, so one consumable is enough per hazard. The fail
  area is whatever lies under the lost crossing.
- A flavour without speed: a spreading hazard replaced by a decaying ward, where each key renews one pillar. This
  still needs nearby keys; speed cannot be fully removed, only hidden.
- **Race the Fuel** (open, temporary, failable): the item that speeds the crossing is required, and the end of the
  crossing fails (a drop, a collapse). Its graph differs from Burning Bridges by being temporary: the lock reopens
  after a refill, so the fail area has a way back.

## Temporary starting open

For all four (Maintained Passage, Fuelled Passage, Juggling Act, Race the Fuel): the way is open and closes for a
moment on its own. A buffer timer runs while the player waits, fights or speeds it with a key.
Open question: if waiting always reopens it, no key is needed, which contradicts AND. Proposal: keep the gate; the
wait is paid for in content (waves keep arriving), and the keys are what skips it.
**Fuelled Passage** needs another name: its current one describes a lock that is closed when empty. Candidate:
"Ebbing Passage".

## Reusable keys

- **Advanced Puzzle**: take concrete puzzles from [[wiki/concepts/environmental-puzzle-variety|environmental puzzle
  variety]].
- **Parkour** (closed, temporary, failable): skill and speed. **Juggling Act** (open, temporary, failable): several
  traps that send the player to the start; the closed time while they cross counts as its closed state. It also
  takes the fallen keys idea above.
- **Fragile Balance** vs **Borrowed Support** (open, permanent): in both the shortcut is lost for good. Fragile
  Balance is failable (a fail area), Borrowed Support is a loss of a shortcut. Failures not made of holes:
  a flooded vault when a counterweight is lifted, a guardian that wakes when a relic leaves its plinth, a ward
  that breaks when a candle goes out.
- **Borrowed key** (complexity, extend): a new lock asks for the reusable key that holds another lock open.
  Proposal: it always takes a generic reusable key; the more locks with reusable keys exist, the likelier it
  applies. Consumable keys qualify only on a shortcut that can be lost. It builds Borrowed Support from any open,
  permanent, required lock with reusable keys, and overlaps the proposed `shared-key`: the difference is the cost.

## Open questions for the owner

- Is "permanent" in Fragile Balance and Borrowed Support only about bistability, as read from your notes, or about
  the keys being lost?
- Drop or merge Maintained Passage and Broken Cycle?
- Keep gate semantics for waiting, or let a wait replace the keys?
