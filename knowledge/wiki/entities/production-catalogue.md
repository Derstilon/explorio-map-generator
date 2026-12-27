---
type: entity
title: "Production catalogue"
created: 2026-11-23
updated: 2026-11-23
status: developing
tags:
  - entity
  - graph-grammar
entity_type: specification
role: "Lock-and-key graph grammar productions P1–P9 of the dev branch"
first_mentioned: "[[wiki/sources/source-dev-productions-doc|Productions doc]]"
related:
  - "[[wiki/concepts/graph-grammar-productions|Graph grammar productions]]"
  - "[[wiki/entities/puzzle-archetype-matrix|Puzzle archetype matrix]]"
  - "[[wiki/questions/inconsistencies-sheet-doc-code|Inconsistencies]]"
sources:
  - "[[wiki/sources/source-dev-productions-doc|Productions doc]]"
  - "[[wiki/sources/source-product-sheet-key-lock-matrix|Product sheet]]"
  - "[[wiki/sources/source-dev-code-snapshot|Dev code snapshot]]"
claim_ids:
  - clm-explorio-only-p1-implemented
---

# Production catalogue

Navigation: [[wiki/maps/explorio-knowledge-map|Knowledge map]]

Source: `lock_and_key_productions/productions.md` on `dev` (mermaid class
diagrams, pattern → replacement). Nodes marked `*` are new.

Most productions come in three variants, by what the new lock is inserted in
front of:

- **a** – a new empty area,
- **b** – an existing closed lock,
- **c** – an existing key to a closed lock.

PERM in the rows below is bistable in the code and the archetype list, and TEMP is stable (renamed 2026-12-27).

| # | Name | New lock | New keys | Effect | Sheet row | Code |
|---|---|---|---|---|---|---|
| 1 | Chest | AND · CLOSED · PERM · keys 1 | 1 consumable primary | put a node behind a chest-like lock | LP 1 Locked Chest | 1b ≈ `L2`, 1c ≈ `L1` |
| 2 | Gate | OR · CLOSED · TEMP · keys 2 | 2 reusable primary, one on each side | gate openable from both sides | LP 50 Gate Lock | – |
| 3 | Decision | OR · **OPEN** · PERM · keys 2 | consumable primary + reusable **clue** | a decider key changes which obstacle opens the lock | LP 49 Pick your poison (sheet says Closed) | – |
| 4 | Tripwire | NOR · OPEN · PERM · FAILABLE · keys 2 | consumable primary, optional | trap an area behind a tripwire; parent `X != FAILABLE` | LP 45 Tripwire trap (sheet P5) | – |
| 5 | Ambush | NAND · OPEN · TEMP · OPTIONAL · keys 1 | reusable primary inside the area | area with its key inside works as an ambush | LP 73 Ambush at the Gate (sheet P4, XOR/consumable) | – |
| 6 | Tool assist | OR · CLOSED · TEMP · FAILABLE · keys 2 | consumable primary + consumable spare | obstacle passable with a consumable tool | LP 55 Tool assist | – |
| 7a | Sequence lock | AND · CLOSED · PERM | consumable primary, failable | one lock, a fail area and a success area | LP 5 | – |
| 7b | Gambit puzzle | OR · CLOSED · PERM · FAILABLE · keys 2 | consumable primary + spare | two equal areas, only one opens for good | LP 53 | – |
| 7c | Death trap | NOR · CLOSED · TEMP · FAILABLE | reusable clue | failure drops the player into a fail area with a way back | LP 38 | – |
| 8 | Complexity increase | (any lock with < 3 keys, failable only if its keys are traps) | +1 key | adds a key to an existing puzzle lock | – | – |
| 9 | Failure decrease | – | – | adds a **secret** edge from the area before a failable lock to the area behind it | – | – |
| 13 | Advanced puzzle | AND · CLOSED · bistable · keys 2 | 2 reusable | a puzzle set once, then open for good | Advanced Puzzle | `P13` |
| 14 | Borrowed support | AND · OPEN · bistable · OPTIONAL | 2 reusable supports | a shortcut held by supports, with a longer way beside it | Borrowed Support | `P14` |
| 15 | Legendary quest | AND · CLOSED · bistable · FAILABLE | 2 reusable pieces + a fake (trap key) | a set quest with a fake piece | Legendary Quest | `P15` |
| 16 | Fragile balance | AND · OPEN · bistable · FAILABLE | 2 reusable | an open path lost for good when disturbed | Fragile Balance | `P16` |
| 17 | Broken cycle | AND · CLOSED · stable | 2 reusable links | works while the links stay, shuts again | Broken Cycle | `P17` |
| 18 | Maintained passage | AND · OPEN · stable · OPTIONAL | 2 reusable | an open shortcut kept up, with a longer way beside it | Maintained Passage | `P18` |
| 19 | Parkour | AND · CLOSED · stable · FAILABLE | 2 reusable triggers | a course open for a moment | Parkour | `P19` |
| 19t | Parkour, timed | as 19 | as 19 | the lock and its inputs are `anchored`: they stay together | same archetype | `P19t` |
| 20 | Juggling act | AND · OPEN · stable · FAILABLE | 2 reusable | inputs held to keep the way open | Juggling Act | `P20` |
| 20t | Juggling act, timed | as 20 | as 20 | the lock and its inputs are `anchored`: they stay together | same archetype | `P20t` |
| 21 | Toll path | AND · OPEN · bistable · OPTIONAL | 2 consumable payments | a paid shortcut, with a longer way beside it | Toll Path | `P21` |
| 22 | Burning bridges | AND · OPEN · bistable · FAILABLE | 2 consumable, beside the lock | a path saved or lost for good | Burning bridges | `P22` |
| 22t | Burning bridges, timed | as 22 | as 22 | the lock and its inputs are `anchored`: they stay together | same archetype | `P22t` |
| 23 | Recharge lock | AND · CLOSED · stable | 2 consumable | opens for a while, then needs a new set | Recharge Lock | `P23` |
| 24 | Ebbing passage | AND · OPEN · stable · OPTIONAL | 2 consumable, a refill behind | an open shortcut that ebbs shut, with a longer way beside it | Ebbing Passage (was Fuelled Passage) | `P24` |
| 24t | Ebbing passage, timed | as 24 | as 24 | the lock and its inputs are `anchored`: they stay together | same archetype | `P24t` |
| 25 | Timed offering | AND · CLOSED · stable · FAILABLE | 2 consumable, a refill in the fail area | a short window; a miss can be made good | Timed Offering | `P25` |
| 25t | Timed offering, timed | as 25 | as 25 | the lock and its inputs are `anchored`: they stay together | same archetype | `P25t` |
| 26 | Race the fuel | AND · OPEN · stable · FAILABLE | 2 consumable, a refill in the fail area | fuel spent while crossing | Race the Fuel | `P26` |
| 26t | Race the fuel, timed | as 26 | as 26 | the lock and its inputs are `anchored`: they stay together | same archetype | `P26t` |

Productions 8 and 9 are meta-rules: they tune difficulty and recoverability
instead of adding a new archetype.

## Implementation status

All productions are in code as `lock_and_key_productions/rules.py`: `P1a`–`P1c`,
`P2a`–`P2c`, `P3a`–`P3c`, `P4`, `P5`, `P6`, `P7a`–`P7c`, `P8`, `P9` and `P9b`, each with a
role (proposal for part 4: `spread`, `filler`, `objective`, `meta`).

They follow the diagrams, with the [[wiki/questions/owner-decisions|owner decisions of 2026-11-26]]
where the sheet and the doc disagree: sheet numbering (4 = Ambush, 5 = Tripwire),
P3's lock CLOSED, Ambush as XOR with a consumable key, P7a's lock FAILABLE. So the
table above still shows the doc's attributes for P3, P4, P5 and 7a.

Details the diagrams leave open, as implemented:
- `X` is the access mode of the matched area (a), lock (b) or key (c). New areas
  and keys take it; an ordinary lock in failable content is OPTIONAL, as FAILABLE on
  a lock means the lock itself can be failed (owner decision 2026-12-25).
- Variant b matches any closed lock but a Death trap's, which stays with its trap key.
- Variant c matches any key but a trap key, including the goal key, whose lock is the open
  entrance; that is how the goal moves deeper.
- Tripwire and Death trap have one trap key, which P8 can duplicate; Sequence lock
  has a trap key and an ordinary one (owner decision 2026-12-25). Tripwire's area returns to the
  area before it (edge mode `returns`).
- A lock opened only by a clue takes its key usage from the clue; no production
  builds one now.
- P8 skips the entrance lock and needs a primary key to copy its usage from.
- P10 replaces a secret passage with a secret lock (`bypass`), not where the area behind it has a one-way back; P11 adds a disarm key to a Death trap's fail area;
  P12a (Quick Choice) and P12b (Cipher, with a clue) put the goal behind a choice of two. P12a, P12b and P7a are `objective`.
- P1m is the chest around a Tripwire trigger (`trapped`, with a clue; its inside is `bait`). P3's consumable keys
  Ambush's key, and the
  lock and key on the long way from a fail area are `guarded`; no production locks a guarded key away.
- Tool assist's spare lies behind the lock; P9c replaces it with a secret passage.
- P7ao is the Sequence lock of optional content, with one-way ways back instead of a way to the success area.
- Passages are found from inside (`found_from`); passages and one-way ways back behind a temporary lock are
  `permanent`. They may look alike in the game, but the one-way one is used once.
- P9 adds the secret passage in both directions and only once per lock. Into a fail
  area it does so rarely (`RARE_CHANCE`), and not where a one-way back exists: there
  `P9b` replaces the way back, just as rarely. A passage to a fail area never moves
  behind another lock.
- P7a is the only `objective`: it matches the area holding the goal, moves the
  goal into its success area and adds a secret lock from the fail area to it in the
  same step ([[wiki/questions/owner-decisions|owner decision 2026-12-25]]). P7b is
  a filler.
- Fillers have a variant d (P2d, P3d, P4d) that moves a secret passage's
  entrance behind the new lock; a passage never moves into a failable area or
  behind a failable lock (so Death trap has no variant d), and P9 does not add a
  passage again where one was moved away.
