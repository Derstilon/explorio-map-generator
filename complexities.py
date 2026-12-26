"""Complexities: what productions do with a lock relative to what is already in the graph, from data/complexities.yaml.

The links to archetypes and other targets are typed by hand; tests/test_complexities.py checks them against what the
productions do on generated graphs.
"""
from dataclasses import dataclass
from pathlib import Path

import yaml

from archetypes import Catalogue

DEFAULT_PATH = Path(__file__).parent / 'data' / 'complexities.yaml'

GROUPS = ('enclose', 'extend')
STATUSES = ('implemented', 'proposed')
# what a complexity can be done to besides an archetype
OTHER_TARGETS = ('side-lock', 'new-area', 'goal-key', 'secret-passage', 'way-back')
COMMON_FIELDS = ('id', 'name', 'group', 'status', 'play_pattern')
FIELDS = {'implemented': ('productions', 'archetypes', 'notes', 'candidates'), 'proposed': ('candidates',)}


class ComplexityError(ValueError):
    pass


@dataclass(frozen=True)
class Complexity:
    id: str
    name: str
    group: str
    status: str
    play_pattern: str
    productions: tuple = ()
    only_for: str = ''  # empty when it fits any lock or key
    archetypes: tuple = ()  # archetype ids and OTHER_TARGETS
    notes: tuple = ()
    candidates: tuple = ()  # archetype ids


def _parse_entry(index: int, entry, catalogue: Catalogue, productions) -> Complexity:
    def error(message):
        name = entry.get('id') if isinstance(entry, dict) else None
        return ComplexityError(f'complexity entry {index + 1}{f" ({name})" if name else ""}: {message}')

    if not isinstance(entry, dict):
        raise error('is not a mapping')
    missing = set(COMMON_FIELDS) - {field for field, value in entry.items() if value}
    if missing:
        raise error(f'missing {sorted(missing)}')
    for field, values in (('group', GROUPS), ('status', STATUSES)):
        if entry[field] not in values:
            raise error(f'{field} {entry[field]!r} is not one of {list(values)}')
    unknown = set(entry) - set(COMMON_FIELDS) - {'only_for'} - set(FIELDS[entry['status']])
    if unknown:
        raise error(f'fields {sorted(unknown)} do not belong to a {entry["status"]} entry')
    lists = {field: tuple(entry.get(field) or ()) for fields in FIELDS.values() for field in fields}
    if entry['status'] == 'implemented' and not (lists['productions'] and lists['archetypes']):
        raise error('an implemented entry needs productions and archetypes')
    for field, known in (('productions', productions), ('archetypes', {*catalogue.by_id, *OTHER_TARGETS}),
                         ('candidates', catalogue.by_id)):
        unknown = [value for value in lists[field] if value not in known]
        if unknown:
            raise error(f'unknown {field} {unknown}')
    return Complexity(**{field: str(entry[field]).strip() for field in COMMON_FIELDS},
                      only_for=str(entry.get('only_for') or '').strip(), **lists)


def parse(entries: list, catalogue: Catalogue, productions) -> dict:
    """{id: Complexity} in the file's order; `productions` are the names of all productions."""
    if not isinstance(entries, list):
        raise ComplexityError('the complexity file must hold a list of entries')
    result = {}
    for index, entry in enumerate(entries):
        complexity = _parse_entry(index, entry, catalogue, productions)
        if complexity.id in result or complexity.name in {other.name for other in result.values()}:
            raise ComplexityError(f'two complexities have the id {complexity.id} or the name {complexity.name!r}')
        result[complexity.id] = complexity
    covered = {name for complexity in result.values() for name in complexity.productions}
    missing = [name for name in productions if name not in covered]
    if missing:
        raise ComplexityError(f'productions {missing} belong to no complexity')
    return result


def load(catalogue: Catalogue, productions, path: Path = DEFAULT_PATH) -> dict:
    with Path(path).open(encoding='utf-8') as file:
        return parse(yaml.safe_load(file), catalogue, productions)
