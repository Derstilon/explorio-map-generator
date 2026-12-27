"""Archetypes for the GUI's archetype view: each matrix cell with the productions creating it and the graphs they build.

Which productions create an archetype is found by running them on the seed graph, not read from the data file's
`productions` field. Each archetype also carries the complexities (complexities.py) it is applied as and can
receive. Secret passages, secret locks and clues are additions to an archetype, not part of what it is, so
its core graph leaves them out. A one-way way back stays: without it the player could be locked in.
"""
from functools import lru_cache
from random import Random

import networkx as nx

import complexities
from archetypes import DIMENSIONS, lock_archetype
from complexity_graphs import GRAPHS
from lock_and_key_productions import PRODUCTIONS
from main import ARCHETYPES, base_graph
from nodes import Access, KeyType
from story_export import graph_to_json

COMPLEXITIES = complexities.load(ARCHETYPES, PRODUCTIONS)
# names of the targets that are not archetypes
TARGET_NAMES = {'side-lock': 'side lock', 'new-area': 'new empty area', 'goal-key': 'goal key',
                'secret-passage': 'secret passage', 'way-back': 'fail area with a way back'}


def without_seed_nodes(G: nx.DiGraph) -> nx.DiGraph:
    """Drop the entrance lock and the goal key, which are not part of the archetype."""
    G = G.copy()
    G.remove_nodes_from(['L0', 'K0'])
    for _, data in G.nodes(data=True):
        if data['type'] == 'access':
            data['keys'] = data['keys'] - {'K0'}
    return G


def bypass_locks(G: nx.DiGraph) -> set:
    """Every bypass lock: a secret lock (an addition) or the longer way beside a shortcut (part of its archetype)."""
    return {node for node, data in G.nodes(data=True) if data.get('bypass')}


def secret_locks(G: nx.DiGraph) -> set:
    return {node for node in bypass_locks(G) if not G.nodes[node].get('long_way')}


def main_lock(G: nx.DiGraph) -> str:
    """The lock a graph shows, apart from the entrance and bypass locks."""
    [lock] = [node for node, data in G.nodes(data=True)
              if data['type'] == 'lock' and not data.get('bypass') and data.get('role') != 'start']
    return lock


def core_graph(G: nx.DiGraph) -> tuple:
    """(the graph without additions, the additions left out: `bypass`, `clue`, `secret`)."""
    core = G.copy()
    passages = [(u, v) for u, v, mode in G.edges(data='mode') if mode == 'secret']
    clues = {node for node, data in G.nodes(data=True) if data.get('key_type') == KeyType.CLUE}
    bypasses = secret_locks(G)
    removed = clues | bypasses | {key for lock in bypasses for key in G.nodes[lock]['keys']}
    core.remove_edges_from(passages)
    core.remove_nodes_from(removed)
    for _, data in core.nodes(data=True):
        for field in ('keys', 'locks'):
            if field in data:
                data[field] = data[field] - removed
    return core, [name for name, found in (('bypass', bypasses), ('clue', clues), ('secret', passages)) if found]


def build(names: list) -> nx.DiGraph | None:
    """The seed graph with the productions applied in turn; rare matches included. None when one doesn't
    match."""
    G = base_graph()
    return G if all(PRODUCTIONS[name].apply(G, Random(0), allow_rare=True) for name in names) else None


@lru_cache(maxsize=1)
def production_graphs() -> dict:
    """{archetype id: its graphs}: each production's core graph, its full result when that has additions, and then
    what a meta production (P8 to P11) makes of the result.

    A graph is {productions, then, left_out, areas, shape, graph}. `productions` holds every variant that builds this same
    graph, `then` the meta production applied after it, or None, and `left_out` the additions a core graph lacks.
    """
    found = {}

    def add(archetype, name, then, left_out, G):
        graphs = found.setdefault(archetype.id, [])
        graph = graph_to_json(G)
        same = next((entry for entry in graphs if entry['graph'] == graph), None)
        if same:
            same['productions'].append(name)
        else:
            graphs.append({'productions': [name], 'then': then, 'left_out': left_out, 'areas': areas_behind(G),
                           'shape': graph_shape(G), 'graph': graph})

    metas = [name for name, production in PRODUCTIONS.items() if production.role == 'meta']
    for then in (None, *metas):
        for name in PRODUCTIONS:
            G = None if name in metas else build([name, then] if then else [name])
            if G is None:
                continue
            archetype = lock_archetype(ARCHETYPES, G, main_lock(G))
            G = without_seed_nodes(G)
            core, left_out = core_graph(G)
            if left_out and not then:
                add(archetype, name, None, left_out, core)
            add(archetype, name, then, [], G)
    return found


def areas_behind(G: nx.DiGraph) -> str:
    lock = main_lock(G)
    return {1: 'one-area', 2: 'two-areas'}[len(Access.access_successors(G, lock))]


def graph_shape(G: nx.DiGraph) -> str:
    """How a graph looks: `one-area` or `two-areas` behind the lock, with `-bypass` (a bypass lock), `-returns` (a
    one-way way back) or `-secret` (a secret passage) added. Keys don't count.
    """
    connections = {mode for _, _, mode in G.edges(data='mode')} - {'access', 'unlocks'}
    return '-'.join([areas_behind(G), *(['bypass'] if bypass_locks(G) else []), *sorted(connections)])


def creators(graphs: list) -> list:
    return graphs[0]['productions'] if graphs else []


def archetype_link(id: str) -> dict:
    """{id, name} of an archetype, or of another target, which has no id to link to."""
    if id in TARGET_NAMES:
        return {'id': None, 'name': TARGET_NAMES[id]}
    return {'id': id, 'name': ARCHETYPES.by_id[id].label}


@lru_cache(maxsize=1)
def complexity_list() -> list:
    """Every complexity in the file's order, as JSON-ready dicts.

    `applied_by` lists the archetypes whose locks an enclose complexity puts in front of something: those created by a
    production with the number of one of its productions, so all variants of a number count. `targets` is what it can
    enclose or extend, `candidates` the archetypes that could serve a proposed one.
    """
    numbers = {id: {PRODUCTIONS[name].number for name in creators(graphs)}
               for id, graphs in production_graphs().items()}
    result = []
    for entry in COMPLEXITIES.values():
        applying = {PRODUCTIONS[name].number for name in entry.productions} if entry.group == 'enclose' else set()
        result.append({
            'id': entry.id,
            'name': entry.name,
            'group': entry.group,
            'status': entry.status,
            'play_pattern': entry.play_pattern,
            'only_for': entry.only_for,
            'productions': list(entry.productions),
            'graph': GRAPHS[entry.id],
            'notes': list(entry.notes),
            'applied_by': [archetype_link(archetype.id) for archetype in ARCHETYPES
                           if numbers.get(archetype.id, set()) & applying],
            'targets': [archetype_link(id) for id in entry.archetypes],
            'candidates': [archetype_link(id) for id in entry.candidates],
        })
    return result


def complexity_links(archetype: str, field: str) -> list:
    return [{'id': entry['id'], 'name': entry['name']} for entry in complexity_list()
            if any(link['id'] == archetype for link in entry[field])]


@lru_cache(maxsize=1)
def archetype_list() -> list:
    """Every archetype in matrix order, as JSON-ready dicts.

    `created_by` lists {production, number} and `graphs` the graphs these productions build (see
    production_graphs). Both are empty for combinations no production creates. `shape` groups the archetypes by the
    number of areas behind the lock (see areas_behind), and is None without a graph.
    """
    created = production_graphs()
    result = []
    for archetype in ARCHETYPES:
        graphs = created.get(archetype.id, [])
        result.append({
            'id': archetype.id,
            'name': archetype.label,
            'status': archetype.status,
            'combination': dict(zip(DIMENSIONS, archetype.combination)),
            'play_pattern': archetype.play_pattern,
            'unusable_reason': archetype.unusable_reason,
            'examples': list(archetype.examples),
            'details': archetype.details,
            'mechanics': archetype.mechanics,
            'gate_cases': list(archetype.gate_cases),
            'differs_from': [{'id': other, 'name': ARCHETYPES.by_id[other].label, 'text': text}
                             for other, text in archetype.differs_from],
            'notes': list(archetype.notes),
            'created_by': [{'production': name, 'number': PRODUCTIONS[name].number}
                           for name in creators(graphs)],
            'applied_as': complexity_links(archetype.id, 'applied_by'),
            'can_receive': complexity_links(archetype.id, 'targets'),
            'shape': graphs[0]['areas'] if graphs else None,
            'graphs': graphs,
        })
    return result
