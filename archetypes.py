"""Abstract puzzle archetypes: one per cell of the lock/key matrix, loaded from data/archetypes.yaml.

A cell is a combination of key usage × gate × open mode × access × base state
(2 × 6 × 2 × 2 × 2 = 96). Values are the code's enum names, except access,
which the matrix splits only into REQUIRED_OR_OPTIONAL and FAILABLE: whether a
non-failable lock is required or optional depends on where it sits in the
graph, not on its archetype.
"""
import itertools
import logging
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import yaml

from nodes import AccessMode, KeyType, Lock, LockState, LogicGate, OpenMode, Reusability

DEFAULT_PATH = Path(__file__).parent / 'data' / 'archetypes.yaml'

# Order of the values; entries in the data file are sorted by gate, then key usage, open mode, access, base state.
KEY_USAGES = ('REUSABLE', 'CONSUMABLE')
GATES = ('AND', 'OR', 'NAND', 'NOR', 'XOR', 'XNOR')
OPEN_MODES = ('PERMANENT', 'TEMPORARY')
ACCESSES = ('REQUIRED_OR_OPTIONAL', 'FAILABLE')
BASE_STATES = ('CLOSED', 'OPEN')
DIMENSIONS = {'key_usage': KEY_USAGES, 'gate': GATES, 'open_mode': OPEN_MODES, 'access': ACCESSES,
              'base_state': BASE_STATES}
STATUSES = ('named', 'proposed', 'unusable')
# Productions that create an archetype; meta productions 8 to 11 only change what exists.
KNOWN_PRODUCTIONS = ('1', '2', '3', '4', '5', '6', '7a', '7b', '7c', '12a', '12b')
FIELDS = ('id', 'combination', 'name', 'status', 'play_pattern', 'unusable_reason', 'productions', 'sheet_lp',
          'examples', 'details', 'mechanics', 'gate_cases', 'differs_from', 'notes')
GATE_CASES = ('none_active', 'one_active', 'some_active', 'all_active')

FILE_HEADER = """\
# Abstract puzzle archetypes: one entry per cell of the 96-cell lock/key matrix.
# Loaded and validated by archetypes.py; seeded once by tools/import_archetype_sheet.py, then edited by hand.
#
# id               stable slug, used in the code and the JSON export
# combination      key_usage (REUSABLE, CONSUMABLE), gate (AND, OR, NAND, NOR, XOR, XNOR),
#                  open_mode (PERMANENT, TEMPORARY), access (REQUIRED_OR_OPTIONAL, FAILABLE),
#                  base_state (CLOSED, OPEN)
# name             archetype name; empty only for unusable cells
# status           named (confirmed by the owner), proposed (waiting for the owner) or unusable
# play_pattern     one abstract line: what the player does, no theme (named and proposed)
# unusable_reason  why the cell can't be used (unusable only)
# productions      production numbers that create this archetype, e.g. ['1'], ['7a']
# sheet_lp         LP number of the product sheet row; empty for cells the sheet lacks
# examples         the sheet's examples, translated and shortened; for cells the sheet left empty,
#                  or where its text fits another cell better, proposed ones; reference for flavours,
#                  not read by the generator
#
# Optional, for the archetype view; so far on the archetypes a production creates:
# details          what the archetype is about, beyond the play pattern
# mechanics        how its lock and inputs behave
# gate_cases       what happens with none_active, one_active, some_active (not all) and all_active inputs;
#                  clues are not counted; a trap key counts only where it is one of the choices: on a NOR lock,
#                  whose inputs are all traps, and as the wrong one in Quick Choice and Cipher
# differs_from     {id of a similar archetype: what sets the two apart}
# notes            what the lock and its keys can be, and what content has to keep true
#
# Gates count the active inputs: AND all, OR at least one, NAND not all, NOR none, XOR exactly one,
# XNOR none or all. Order and timing between inputs are left to the room-map and content steps.
#
# Failure costs never destroy what the player carries: a failable cell costs a reward lying on the path or
# elsewhere, access lost for good, consumables the player chose to spend, a threat's own supplies the player
# could have won, or a fail area to escape.
# A consumable key the player can also spend on something else (a wrong input, another lock) makes a
# Required/Optional cell failable in practice. When such a cell gets its content, its keys need to have no other
# use or come from a supply that refills; the examples don't repeat this.

"""

log = logging.getLogger(__name__)


class ArchetypeError(ValueError):
    pass


@dataclass(frozen=True)
class Archetype:
    id: str
    combination: tuple
    name: str
    status: str
    play_pattern: str
    unusable_reason: str
    productions: tuple
    sheet_lp: int | None
    examples: tuple
    details: str
    mechanics: str
    gate_cases: tuple  # one text per GATE_CASES, or empty
    differs_from: tuple  # (archetype id, text) pairs
    notes: tuple

    @property
    def label(self) -> str:
        return self.name or self.id


def all_combinations():
    """Every matrix cell as (key_usage, gate, open_mode, access, base_state), in the data file's order."""
    for gate, key_usage, open_mode, access, base_state in itertools.product(
            GATES, KEY_USAGES, OPEN_MODES, ACCESSES, BASE_STATES):
        yield key_usage, gate, open_mode, access, base_state


def combination_slug(combination: tuple) -> str:
    return '-'.join(value.lower().replace('_', '-') for value in combination)


def describe(combination: tuple) -> str:
    return ' · '.join(combination)


def _entry_error(index: int, entry, message: str) -> ArchetypeError:
    name = entry.get('id') if isinstance(entry, dict) else None
    return ArchetypeError(f'archetype entry {index + 1}{f" ({name})" if name else ""}: {message}')


def _parse_entry(index: int, entry) -> Archetype:
    if not isinstance(entry, dict):
        raise _entry_error(index, entry, 'is not a mapping')
    unknown = set(entry) - set(FIELDS)
    missing = {'id', 'combination', 'status'} - set(entry)
    if unknown or missing:
        raise _entry_error(index, entry, f'unknown fields {sorted(unknown)}' if unknown else f'missing {sorted(missing)}')
    combination = entry['combination']
    if not isinstance(combination, dict) or set(combination) != set(DIMENSIONS):
        raise _entry_error(index, entry, f'combination needs exactly the keys {list(DIMENSIONS)}')
    for dimension, values in DIMENSIONS.items():
        if combination[dimension] not in values:
            raise _entry_error(index, entry, f'{dimension} {combination[dimension]!r} is not one of {list(values)}')
    if entry['status'] not in STATUSES:
        raise _entry_error(index, entry, f'status {entry["status"]!r} is not one of {list(STATUSES)}')
    gate_cases = entry.get('gate_cases') or {}
    if gate_cases and (not isinstance(gate_cases, dict) or set(gate_cases) != set(GATE_CASES)):
        raise _entry_error(index, entry, f'gate_cases needs exactly the keys {list(GATE_CASES)}')
    differs_from = entry.get('differs_from') or {}
    if not isinstance(differs_from, dict):
        raise _entry_error(index, entry, 'differs_from needs archetype ids mapped to texts')
    archetype = Archetype(
        id=str(entry['id'] or ''),
        combination=tuple(combination[dimension] for dimension in DIMENSIONS),
        name=str(entry.get('name') or ''),
        status=entry['status'],
        play_pattern=str(entry.get('play_pattern') or '').strip(),
        unusable_reason=str(entry.get('unusable_reason') or '').strip(),
        productions=tuple(str(production) for production in entry.get('productions') or ()),
        sheet_lp=entry.get('sheet_lp'),
        examples=tuple(entry.get('examples') or ()),
        details=str(entry.get('details') or '').strip(),
        mechanics=str(entry.get('mechanics') or '').strip(),
        gate_cases=tuple(gate_cases[case] for case in GATE_CASES) if gate_cases else (),
        differs_from=tuple(differs_from.items()),
        notes=tuple(entry.get('notes') or ()),
    )
    if not archetype.id:
        raise _entry_error(index, entry, 'id is empty')
    if archetype.status in ('named', 'proposed'):
        if not archetype.name or not archetype.play_pattern:
            raise _entry_error(index, entry, f'a {archetype.status} entry needs a name and a play pattern')
    elif not archetype.unusable_reason:
        raise _entry_error(index, entry, 'an unusable entry needs an unusable_reason')
    unknown_productions = set(archetype.productions) - set(KNOWN_PRODUCTIONS)
    if unknown_productions:
        raise _entry_error(index, entry, f'unknown productions {sorted(unknown_productions)}')
    return archetype


class Catalogue:
    """Validated archetypes, looked up by id or by combination."""

    def __init__(self, entries: list):
        if not isinstance(entries, list):
            raise ArchetypeError('the archetype file must hold a list of entries')
        archetypes = [_parse_entry(index, entry) for index, entry in enumerate(entries)]
        self.by_combination = {}
        self.by_id = {}
        names = {}
        for archetype in archetypes:
            if archetype.combination in self.by_combination:
                raise ArchetypeError(f'archetypes {self.by_combination[archetype.combination].id} and {archetype.id} '
                                     f'share the combination {describe(archetype.combination)}')
            if archetype.id in self.by_id:
                raise ArchetypeError(f'two archetypes have the id {archetype.id}')
            self.by_combination[archetype.combination] = archetype
            self.by_id[archetype.id] = archetype
            if archetype.name:
                if archetype.name in names:
                    raise ArchetypeError(f'archetypes {names[archetype.name]} and {archetype.id} share the name '
                                         f'{archetype.name!r}')
                names[archetype.name] = archetype.id
        for archetype in archetypes:
            for other, _ in archetype.differs_from:
                if other not in self.by_id or other == archetype.id:
                    raise ArchetypeError(f'archetype {archetype.id} differs_from {other!r}, which is not another '
                                         'archetype')
        missing = [combination for combination in all_combinations() if combination not in self.by_combination]
        if missing:
            raise ArchetypeError(f'{len(missing)} combinations have no entry, e.g. {describe(missing[0])}')

    def __iter__(self):
        return iter(self.by_combination[combination] for combination in all_combinations())

    def lookup(self, key_usage: str, gate: str, open_mode: str, access: str, base_state: str) -> Archetype:
        """Find the archetype of a combination; REQUIRED and OPTIONAL access count as REQUIRED_OR_OPTIONAL."""
        if access in (AccessMode.REQUIRED.name, AccessMode.OPTIONAL.name):
            access = 'REQUIRED_OR_OPTIONAL'
        return self.by_combination[(key_usage, gate, open_mode, access, base_state)]


def load(path: Path = DEFAULT_PATH) -> Catalogue:
    with Path(path).open(encoding='utf-8') as file:
        return Catalogue(yaml.safe_load(file))


def lock_key_usage(G: nx.DiGraph, lock: str) -> str | None:
    """Key usage of a lock, taken from its primary keys (all its keys when it has no primary key, e.g. a lock
    opened by a clue alone): CONSUMABLE when any of them is consumable. A spent key counts as the primary key it was.

    None when the lock has no keys or one of them is outside the matrix (DUNGEON).
    """
    keys = G.nodes[lock]['keys']
    primary = {key for key in keys
               if G.nodes[key]['key_type'] == KeyType.PRIMARY or G.nodes[key].get('intent') == 'spent'}
    usages = {G.nodes[key]['reusability'] for key in primary or keys}
    if not usages or Reusability.DUNGEON in usages:
        return None
    return Reusability.CONSUMABLE.name if Reusability.CONSUMABLE in usages else Reusability.REUSABLE.name


def lock_archetype(catalogue: Catalogue, G: nx.DiGraph, lock: str) -> Archetype | None:
    """The archetype of a lock node, or None when the lock lies outside the matrix (the DUNGEON entrance).

    A lock with a spent key keeps the archetype it had before the key was used: it started closed.
    """
    data = G.nodes[lock]
    key_usage = lock_key_usage(G, lock)
    if key_usage is None or data['open_mode'] == OpenMode.DUNGEON:
        return None
    gate: LogicGate = data['logic_gate']
    state = LockState.CLOSED if Lock.is_spent(G, lock) else data['lock_state']
    return catalogue.lookup(key_usage, gate.name, data['open_mode'].name, data['access_mode'].name, state.name)


def tag_locks(catalogue: Catalogue, G: nx.DiGraph):
    """Set `archetype` (the id) on every lock in the matrix; warn when a lock newly gets an unusable archetype."""
    for lock, data in G.nodes(data=True):
        if data['type'] != 'lock' or data.get('bypass'):
            continue
        archetype = lock_archetype(catalogue, G, lock)
        if archetype is None:
            data.pop('archetype', None)
            continue
        if archetype.status == 'unusable' and data.get('archetype') != archetype.id:
            log.warning('lock %s has the unusable combination %s: %s', lock, describe(archetype.combination),
                        archetype.unusable_reason)
        data['archetype'] = archetype.id
