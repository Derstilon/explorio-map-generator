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
could serve.
