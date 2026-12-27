---
type: question
title: "Owner decisions"
created: 2026-11-23
updated: 2026-11-24
status: developing
tags:
  - question
  - decision
question: "What has the project owner decided about open design points?"
assessment: accepted
risk: normal
related:
  - "[[wiki/questions/inconsistencies-sheet-doc-code|Inconsistencies]]"
  - "[[wiki/questions/scope-and-open-questions|Scope and open questions]]"
claim_ids:
  - clm-explorio-decision-way-back-after-one-way-link
  - clm-explorio-decision-no-short-way-back
  - clm-explorio-decision-graph-first-into-room-map
  - clm-explorio-decision-wfc-both-uses
  - clm-explorio-decision-levitation-crosses-chasms
  - clm-explorio-decision-biome-names-deferred
---

# Owner decisions

Navigation: [[wiki/maps/explorio-knowledge-map|Knowledge map]]

Decisions the project owner gave in conversation. Newest first. Each one
resolves an item in [[wiki/questions/inconsistencies-sheet-doc-code|Inconsistencies]]
or [[wiki/questions/scope-and-open-questions|Scope and open questions]].

## 2026-12-27

### A shortcut can share its key with a later lock

Proposed as *Same-key shortcut*: a new shortcut to a lock further in opens with that lock's key. It is kept apart from
*Borrowed key*, where the key is already holding a shortcut open and a new lock wants it.

### Moving the goal is Key locked away

The goal is a special, more restricted key, so it has no complexity of its own: *Goal moved deeper* is dropped and
P7a, P12a and P12b count under *Key locked away*.

## 2026-12-26

### A secret passage says from which side it is secret

Some passages are secret from both sides, by chance; the rest only from outside. A passage is never secret from inside
a fail area that has no other way out. In the generator that is a fail area without a one-way way back: the long way
through a side lock does not count. The chance is one in four (`BOTH_SIDES_CHANCE`, not set by the owner).

### Ways back behind a temporary failable lock with consumable keys

A rule for later productions; none builds such a lock today (Tool assist is temporary and failable with consumable keys,
but has no fail area). It takes the setup of a permanent lock, a side lock from the fail area to the success area, plus a
key in the success area that leads back to the area before the lock.

### A lock in front of a passage entrance gets no more keys or clues

A lock added by P2d, P3d or P4d can always be skipped, as the passage's far end is reachable without opening it. It is
marked `skippable`, and complexity increase (P8) leaves it alone.

No required content goes behind it: it is treated like a failable node. The lock is OPTIONAL and the area behind it is
FAILABLE, so objective and trap productions and passage moves skip that area, and what is built there later is FAILABLE
too. Optional content may still go there.

### A trapped chest is never moved

No production puts a trapped chest's lock behind a new lock (the chest is `anchored`). A later content step is expected
to collapse the lock, the inside and the trigger into one realistic trigger.

### Both areas behind a temporary failable lock lead back

Behind a failable lock that shuts again and has reusable keys (P7c Death trap, P12a Quick Choice), the fail area and the
success area each have a one-way way back. The seed picks between two shapes: both lead straight to the area before the
lock, or the success area leads to the fail area and on from there.

### No spent key where another key would be left without a use

An OR lock with another working key has none of its keys spent.

### A spent key can lie anywhere

A note takes the key's place and tells that it was already used.

### A far-end drop is one-way or stays open, by the seed

The seed picks between a one-way drop and a way open in both directions (P16).

### A return shortcut stays open both ways

Once opened, the way of a Return shortcut (P15) is open in both directions.

### Spent keys are as frequent as other complexities

P13 has the same weight as other productions and is not a rare match.

### Complexities are their own category

What a production does with a lock relative to the graph is a
[[wiki/concepts/lock-complexities|complexity]], kept apart from the archetype and linked to it both ways. Both what
productions do today and proposed concepts are listed; proposed ones have no productions or details. Each complexity, proposed
ones too, has a schematic graph in the GUI that only shows the idea: what it adds is tinted, and a new lock comes without its keys. Adding a clue and making
a key guarded are complexities; trap keys stay archetype-specific, except that one more trap added to a NOR trap lock
counts as One more key: it locks the same thing.
A complexity is told apart by what gets locked, not how: Guarded key puts the danger on getting a key (of any
archetype), Guarded approach on a lock that stays in place. Locking away a side lock stays as it is.

### Ambush's key is guarded, and guarded keys are never locked away

P4 marks its key `guarded`. P1c, P2c and P3c skip guarded keys, so a lock never receives the mark. This replaces the
hand-over of the 2026-12-25 decision below.

### The long way from a fail area is guarded

P7a and P12b mark the side lock and the key to it in their fail area `guarded`, so the long way costs something in the
graph itself. The area stays tagged `costly`. A guarded lock is never put behind another lock. This makes Guarded
approach an implemented complexity.

### Death trap has no variant d

No production ever made a passage that was not a fallback, so P7cd never
applied. P7cd and the `fallback` flag are removed: no secret passage moves into
a failable area or behind a failable lock.

### The ambush key is the one that opens

The key in the ambush area opens the way again after the fight. What holds the way
open on entry, and what the ambushers use to shut it, are outside the story graph, so
no key starts active and `starts_active` is gone.

### Passage productions are simpler

Replaces the parts of the entries below about P9b, P9c, P10 and the hidden keys.

- **P9c is gone.** It took the far-side tool away and left a hidden passage as the only way back through a lock that
  shuts again. Removing the consumable may come back later as difficulty tuning.
- **P9b is part of P9.** Where a one-way way back leads out of a fail area, it stays visible and the passage adds only
  the secret way in, as rarely as before.
- **P10** turns a passage into a lock with one key behind it. There is no hidden key outside: skipping a lock is a
  separate complexity. The rules that protected the skipped lock are gone.
- **Long way from the fail area:** neither key is secret. From success the player opens the side lock and visits the
  fail area; from the fail area they use the guarded key.

## 2026-12-25

### A required 50/50 comes in two kinds

Gambit stays optional. In front of the goal a choice of two is either retried (P12a, Quick Choice: the wrong pick drops
into a fail area that returns, keys reusable) or made once (P12b, Cipher: the fail area leads on to the success area
the long way, keys consumable). P10 turns a secret passage into a secret lock with a hidden key outside and an ordinary
one inside; P11 puts a key that disarms a Death trap into its fail area.

### Guarded keys and trapped chests

Pick your poison's consumable keys are tagged `guarded`; a key locked away later passes the tag to its new lock. A
chest may go around a Tripwire's trigger (P1m): it is `trapped`, opening it sets the trigger off, it always has a clue,
and nothing else is ever built inside it. Death trap's trap keys stay where they are; a Sequence Lock's trap key is not
put in a chest, as it only acts when used on its lock. `guarded` is only a mark: placing a
danger there is the content step's job, and the generator does not read it. A trapped
chest's clue is never moved: it stays on the way to the chest, even when the chest moves deeper. *(The chest no longer
moves, 2026-12-26.)*

### Failing a Sequence Lock that holds the goal leads the long way round

No passage from the area before the lock. A secret lock leads from the fail area to the success area: an ordinary key on
the fail side, a secret key on the success side. The fail area is tagged `costly`, and content has to make that cost
plain. A Sequence Lock in optional content (P7ao) has no such lock: failing loses the success area, and one-way ways
back lead from the success area to the fail area and from there to the area before the lock.

### Secret passages are found from inside; one-way ways back stay on permanent doors

Passages and ways back are tagged `permanent` behind temporary locks. Tripwire keeps its one-way way back, and a trigger
not yet set off stays armed. A passage and a one-way way back may look alike; the one-way one is used once (its entrance
opens, crumbles and shuts). Tool assist's spare tool lies on the far side, and a passage may replace it (P9c).

### A failable lock is not the same as a lock in failable content

Replaces the lock part of [[#Failable means content the player can lose access to]].
On an area or key, FAILABLE still means content the player can lose access to. On a
lock it means the lock itself can be failed. A chest (P1) in a failable area stays a
Locked Chest, a gate (P2) a Gate Lock and a decision (P3) Pick your poison. No
production creates Endless Tool any more. A gambit needs both options visibly tied to
the system that locks out the other one, as in P7b.

### Passages, clues and extra keys are additions, not part of an archetype

Secret passages, clue keys and extra keys modify an archetype's graph. A one-way way
back stays part of Tripwire and Death trap: the player can set off the trigger and
rush in before the way closes, and nothing in the graph can rule that out. It may be
dropped only once there is a specific case where it is known to be unnecessary.

### Pick your poison needs a real choice in required content

P3 adds two consumable keys where the lock is required; in optional or failable
content one is enough.

### A secret passage into a fail area is rare

P9 leads one there in about one case in ten. Where the fail area has a one-way back,
the passage replaces it (P9b) and, as the only way out, never moves behind another
lock. Later this should depend on the flavour, see
[[wiki/concepts/flavour-spread-and-archetype-weights|Flavour spread and archetype weights]].

### One name for the area a failed lock leads to: fail area

It replaces "trap area" (P7a) and "killzone" (P7c); the outcome is `fail`. Death trap
forces the player into its fail area, so P7c adds one-way ways back from both
areas (see below for where they lead). Sequence lock only opens its fail area, so it needs none.

### Trap keys and clues

- A key that triggers the fail state is marked `trap`: red outline and tag. On a NOR
  lock (P5, P7c) every key is a trap, so the gate keeps its meaning; Sequence lock
  (P7a) has an ordinary key and a trap key.
- P5 and P7c start with one trap key. Complexity increase (P8) duplicates it with the
  same settings, beside the first.
- A trap key that forces the player into a fail area (Death trap) stays in one area
  with its lock and the way back, so the player can retry. No production moves such a
  lock deeper. A trap key that shuts or opens something for good (Tripwire, Sequence
  lock) may lie away from its lock.
- A trap key lies only in an area that also holds an ordinary key, so a lock never
  leads to nothing but a tripwire.
- A clue doesn't act on the lock, so it shows no usage. It is drawn as a ring with a
  green outline much wider than a trap key's.
- Trap and clue keys show their environment biome too: its border goes around the
  red or green outline.
- TODO, not used yet: a **fake clue**, drawn with both outlines.

### The ambush key starts active

*(Replaced on 2026-12-26.)*

The enemies waiting in the ambush hold the lock's input active from the start, so the
XOR lock (exactly one active) starts open. This is a mark on the key
(`starts_active`), not a sixth matrix dimension: for most archetypes the key's
starting state doesn't matter or can't be used.

### A lock with one key keeps its gate's meaning

The gate describes what happens once complexity increase (P8) adds keys: a Locked
Chest with more keys needs all of them (a key broken into pieces, or a chest with
several locks).

## 2026-11-26

### Productions follow the sheet where it disagrees with the productions doc

Settled while implementing productions 1–9. The sheet wins on numbering and
attributes; the doc's diagrams still give each production's shape.

- **Numbering:** 4 = Ambush at the Gate, 5 = Tripwire trap (the doc has them the
  other way round).
- **P3 Decision:** the lock is CLOSED, so it is Pick your poison (LP 49). The doc
  draws it OPEN, which would make it Point of no return.
- **Ambush:** XOR with a consumable key, as the sheet's LP 73, in the doc's shape
  (key inside the ambush area, optional access). The doc's NAND with a reusable
  key would be Overloaded Circuit (LP 26).
- **P7a Sequence lock:** the lock is FAILABLE, so it is Sequence Lock (LP 5); the
  doc's failable key and trap area stay.

### Objective productions hide the goal

A production with the `objective` role puts the zone's goal behind its lock. P7a
(Sequence lock) matches the area that holds the goal and moves the goal into its
success area. Its lock is failable, so the same step adds a secret passage from
the area to the success area: failing costs the short way, never the goal. P7b
(Gambit) is a filler: only one of its two areas opens for good, so it cannot hold
the goal; its areas hold an equal reward.

### Fillers can move a secret passage's entrance deeper

Fillers get a variant d (P2d, P3d, P4d, P7cd): it moves the entrance of a secret
passage from the matched area behind the filler's new lock, so a passage such as
P7a's no longer starts in the first area. A passage that has to stay
non-failable (a fallback, like P7a's and P9's) can't move into a failable area
or behind a failable lock, so P7cd (Death trap, a failable lock) moves only
passages that are not fallbacks *(P7cd was removed on 2026-12-26)*;
fillers whose new area is always failable (Tripwire, Tool assist, Gambit) have
no variant d.

### Failable means content the player can lose access to

Access mode FAILABLE marks content the player can lose access to, not only a
lock the player can fail. A new lock therefore inherits FAILABLE from the area,
lock or key it is built on: a chest (P1) inside a failable area is a Sequence
Lock, a gate (P2) there is Endless Tool. *(The lock part was replaced on 2026-12-25.)*

## 2026-11-24

### Every one-way link needs a way back

After a one-way link, the player must have a way back. In the later room map
this means every drop needs an accessible path to stairs back up.

- **Accessible:** the way back may cross locks, as long as their keys can be
  reached from where the player lands.
- **Strict mode (config option):** the locks on the way back must not be
  failable. That rules out locks with access FAILABLE and locks opened by a
  consumable key that could be wasted before reaching them.
- Consequence (synthesis): the solver needs reachability from any node with a
  given set of keys, not only from the start, and treats a wastable consumable
  key as a failable path.

### Point of no return and Burning bridges: no short way back

[[wiki/entities/puzzle-archetype-matrix|Point of no return]] (LP 57) and
Burning bridges (LP 13) mean **no short way back**: the collapse removes the
quick route, and the long way back must still exist. Both archetypes stay
usable under the rule above.

## 2026-11-23

### Generation order: story graph first, forced into a room map

The story layout (lock-and-key graph) is generated first and then **forced into
a room map**. Rooms of the map that the story graph does not use get
**standalone content** (content not driven by the story graph).

- Confirms [[wiki/concepts/story-graph-not-dungeon-layout|Story graph, not dungeon layout]].
- Reading of GDD 06: "lock-and-key grammar" under *room purpose classification*
  describes this mapping step, not geometry-first generation
  ([[wiki/concepts/room-shape-types-and-layout-methods|Room shape types and layout methods]]).
- Implies a pipeline step "embed story graph in room map" and a filler step for
  unused rooms (synthesis).

### Wave Function Collapse is used for both

"Wave function collapse is wave function collapse. We can do both." WFC can
generate geometry (as in GDD 06) and turn abstract elements into concrete
content (as in the dev readme). The two uses are not a conflict.

### Levitation crosses chasms, but cannot rise a layer

Levitation **can cross a chasm**, but the player **cannot float upwards** to go
back to the previous layer. A chasm crossed by levitation is passable; a drop
into it is one-way.

- Overrides GDD 04's "Cannot levitate over [ Chasms ]"
  ([[wiki/concepts/elemental-status-interactions-as-locks-and-keys|Elemental status interactions]]).
- Keeps the sheet's Tool assist example "levitation over a chasm" and Brogue's
  levitation challenge valid.
- Consequence (synthesis): layer descents are one-way even with levitation, so a
  chasm can act as a Point-of-no-return lock between layers.

### Biome names: fix later

The mismatch between the code's biome names and the GDD biome lists is known and
will be fixed later. No action now.
