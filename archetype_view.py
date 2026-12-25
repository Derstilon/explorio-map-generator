"""Archetypes for the GUI's archetype view: each matrix cell with the productions creating it and the graph they build.

Which productions create an archetype is found by running them on the seed graph, in ordinary and in failable
content, not read from the data file's `productions` field: the access mode a production inherits decides which
archetype comes out (P1 makes a Locked Chest, but a Sequence Lock in failable content).
"""
from functools import lru_cache
from random import Random

import networkx as nx

from archetypes import DIMENSIONS, lock_archetype
from lock_and_key_productions import PRODUCTIONS
from main import ARCHETYPES, base_graph
from nodes import Access, AccessMode
from story_export import graph_to_json


def without_seed_nodes(G: nx.DiGraph) -> nx.DiGraph:
    """Drop the entrance lock and the goal key, which are not part of the archetype."""
    G = G.copy()
    G.remove_nodes_from(['L0', 'K0'])
    for _, data in G.nodes(data=True):
        if data['type'] == 'access':
            data['keys'] = data['keys'] - {'K0'}
    return G


def build(names: list, access: AccessMode) -> nx.DiGraph | None:
    """The seed graph in content of this access mode with the productions applied in turn; None when one doesn't match."""
    G = base_graph()
    for node in ('A0', 'K0'):
        G.nodes[node]['access_mode'] = access
    return G if all(PRODUCTIONS[name].apply(G, Random(0)) for name in names) else None


def production_graphs() -> dict:
    """{archetype id: its graphs}: each production's result, then what a meta production (P8, P9) makes of it.

    A graph is {productions, then, failable, shape, graph}. `productions` holds every variant that builds this same
    graph and `then` the meta production applied after it, or None. Ordinary content comes before failable.
    """
    found = {}
    metas = [name for name, production in PRODUCTIONS.items() if production.role == 'meta']
    for then in (None, *metas):
        for access in (AccessMode.REQUIRED, AccessMode.FAILABLE):
            for name in PRODUCTIONS:
                G = None if name in metas else build([name, then] if then else [name], access)
                if G is None:
                    continue
                [lock] = [node for node, data in G.nodes(data=True) if data['type'] == 'lock' and node != 'L0']
                graphs = found.setdefault(lock_archetype(ARCHETYPES, G, lock).id, [])
                G = without_seed_nodes(G)
                graph = graph_to_json(G)
                same = next((entry for entry in graphs if entry['graph'] == graph), None)
                if same:
                    same['productions'].append(name)
                else:
                    graphs.append({'productions': [name], 'then': then, 'failable': access == AccessMode.FAILABLE,
                                   'shape': graph_shape(G), 'graph': graph})
    return found


def graph_shape(G: nx.DiGraph) -> str:
    """How an example graph looks: its areas behind the lock and the extra connection between areas, if any.

    `one-area` or `two-areas`, with `-returns` (a one-way way back) or `-secret` (a secret passage) added. Keys don't
    count.
    """
    lock = next(node for node, data in G.nodes(data=True) if data['type'] == 'lock')
    areas = {1: 'one-area', 2: 'two-areas'}[len(Access.access_successors(G, lock))]
    connections = {mode for _, _, mode in G.edges(data='mode')} - {'access', 'unlocks'}
    return '-'.join([areas, *sorted(connections)])


@lru_cache(maxsize=1)
def archetype_list() -> list:
    """Every archetype in matrix order, as JSON-ready dicts.

    `created_by` lists {production, number, failable} and `graphs` the graphs these productions build (see
    production_graphs). Both are empty for combinations no production creates. `shape` groups the archetypes by how
    their first graph looks (see graph_shape), and is None without a graph.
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
            'created_by': [{'production': name, 'number': PRODUCTIONS[name].number, 'failable': entry['failable']}
                           for entry in graphs if not entry['then'] for name in entry['productions']],
            'shape': graphs[0]['shape'] if graphs else None,
            'graphs': graphs,
        })
    return result
