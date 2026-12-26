---
type: concept
title: "Lock complexities"
created: 2026-12-26
updated: 2026-12-26
status: developing
tags:
  - concept
  - lock-and-key
  - graph-grammar
complexity: intermediate
domain: procedural-generation
related:
  - "[[wiki/concepts/lock-and-key-abstraction|Lock and key abstraction]]"
  - "[[wiki/entities/puzzle-archetype-matrix|Puzzle archetype matrix]]"
  - "[[wiki/entities/production-catalogue|Production catalogue]]"
---

# Lock complexities

Navigation: [[wiki/maps/explorio-knowledge-map|Knowledge map]]

## Core idea

An **archetype** is what a lock is. A **complexity** is what a production does
with a lock relative to what is already in the graph. They are separate
categories, linked both ways: an archetype is *applied as* some complexities and
*can receive* others.

- **Enclose**: a new lock goes in front of something (a new area, a closed lock,
  a key, a trigger, the goal, a secret passage).
- **Extend**: something is added to an existing lock, key or way (a key, a clue,
  a guard, a passage, a side lock).

The catalogue is `data/complexities.yaml`, shown in the GUI's archetype view.
*Implemented* entries name their productions and what they can be done to; tests
compare these links with what the productions do on generated graphs.
*Proposed* entries are concepts only: a name, one line and the archetypes that
could serve. Every entry has a schematic graph (`complexity_graphs.py`).

## Proposed, not built

None of this is in `data/complexities.yaml` or the generator yet.

### Spent key

One of a lock's keys becomes a clue showing it was already used, such as one gem
of three already set in the chest.

- When the lock needs no other key, it is already open. It looks like an Ambush
  or Tripwire doorway, so the player is wary where there is nothing to fear.
- Only for permanent locks that cannot be failed, with an AND or OR gate.
- To build it: the lock keeps its archetype (which is worked out from the start
  state today), and it takes no more keys.

### Skipping

Skipping a lock is its own kind of complexity, apart from a passage that is
turned into a lock.

| Name | What it adds | Only for |
|---|---|---|
| Two-lock bypass | one guarded side lock with a guarded key, parallel to two locks in a row | two closed locks, one behind the other |
| Return shortcut | a key behind a lock that opens a shorter way back | lock and key pairs that are costly to use again: consumable keys, temporary locks, long key trips |
| Far-end drop | a way from a deep area back to an early hub, opened only from the deep side | paths at least three locks deep |

A skip is never the only way, nothing needed later is missed by taking it, and it
moves no existing lock or key.

### Intent

Later layers of the dungeon have to understand why something is there, such as
`spent` on a clue or `bypass` on a side lock. An intent is set on a node like a
flavor:

- It never spreads to neighbours; only biome flavors do.
- Flavors and intent share one pool of at most four per node. The intent is
  placed first, so a node with an intent takes at most three flavors.
  Environment biomes are not part of the pool.
- The lock, key and way of one skip each carry the intent, linked by a shared id.

| Intent | What the player should understand |
|---|---|
| `bypass` | a risky way past two obstacles |
| `return` | you will not have to pay that again |
| `drop` | this leads home |
| `spent` | this was already used |

For skips, later layers give the lock, key and way one motif that differs from
the skipped locks, make the way noticeable from both ends (secret passages
aside), let the key hint at where it is used, and show a bypass's danger before
the player commits.
