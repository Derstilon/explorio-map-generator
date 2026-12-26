"""JSON form of a story graph and of its derivation, for the GUI and for export.

Export schema `explorio.story-graph.v1`:
{
  "schema": "explorio.story-graph.v1",
  "seed": int,
  "params": {"steps": int, "weights": {name: number}, "environment_biomes": bool, "encounter_biomes": bool},
  "nodes": [{"id": str, "type": "access"|"lock"|"key", <attributes>}],
  "edges": [{"source": str, "target": str, "mode": "access"|"unlocks"|"returns"|"secret", <attributes>}]
}
Edge mode `access`: the source makes the target reachable (a physical
connection). Edge mode `unlocks`: the key opens the lock (logic only).
Edge mode `returns`: a one-way way back out of an area behind a lock, to the area before the lock or from a success
area to the fail area beside it. Edge mode `secret`: a secret passage, found from
the area in `found_from`. `secret_from` says from which side it is secret: `outside` (only the side away from
`found_from`) or `both`. It is present in both directions, or only into the area a `returns` edge leads out of: the way
out stays visible, the way in is hidden.
`returns` and `secret` edges carry `permanent`: true where the lock they lead around is temporary. The two may look alike
in the game; a one-way way back is used once (its entrance opens, crumbles and shuts).
A lock with `bypass`: true is a second way past something, the long way from a fail area (`costly`: true) or a lock
in place of a secret passage, opened from behind; it has no archetype. A key with `disarms`: true makes a trap harmless for good: it has an `unlocks`
edge to the trap's lock, but it is not an input of its gate and does not open it.
A lock or a key with `anchored`: true is never moved by a later production. A lock with `skippable`: true stands in
front of a secret passage's entrance: the passage leads to an area that is reachable without opening it. The area behind
such a lock has `access_mode` FAILABLE: the player can skip past it, so nothing needed is there.
`intent` says why a node or edge is there: `spent` on a clue that shows a key of its lock was already used. Such a lock
is OPEN when it needs no other key, and keeps the `archetype` it had before.
A skip is a way past locks: a `bypass` lock with one key, never needed and safe to take. The lock, the key and the two
`access` edges into and out of the lock carry the same `intent` and `skip` (the lock's id). `intent` is `bypass`: a
guarded way past two locks in a row; `return`: a shortcut past a costly lock, with its key behind that lock;
`drop`: a way between a deep area and an early hub, with its key in the deep area. A `drop` lock stands in the hub and stays open both ways, or carries `one_way`: true,
stands in the deep area and only leads to the hub.
`enc_biome` and `intent` together hold at most four entries per node.
A key or a lock with `guarded`: true has a danger around getting to it. A lock with `trapped`: true
(a mimic, an alarm chest) sets off the trigger inside it when opened; the area inside it carries `bait`: true.
Areas and keys carry `access_mode` like locks. Areas behind a lock that opens
several areas carry `outcome`: `success`, `fail` or `choice`.
Keys that trigger their lock's fail state when used carry `trap`: true.
Enum attributes are their names, sets are sorted lists.
Lock nodes carry `archetype`: the id of their entry in data/archetypes.yaml.
The zone entrance (role `start`, open mode DUNGEON) lies outside the matrix
and has none.
"""
from enum import Enum

import networkx as nx

from main import ARCHETYPES, PRODUCTIONS, generate

SCHEMA = 'explorio.story-graph.v1'
HIDDEN_ATTRIBUTES = {'image', 'label'}
EDGE_ATTRIBUTES = ('mode', 'permanent', 'found_from', 'secret_from', 'intent', 'skip')


def plain(value):
    if isinstance(value, Enum):
        return value.name
    if isinstance(value, (set, frozenset)):
        return sorted(plain(item) for item in value)
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return value


def graph_to_json(G: nx.DiGraph) -> dict:
    nodes = [{'id': node, **{key: plain(value) for key, value in sorted(data.items()) if key not in HIDDEN_ATTRIBUTES}}
             for node, data in G.nodes(data=True)]
    edges = [{'source': u, 'target': v, **{key: data[key] for key in EDGE_ATTRIBUTES if key in data}}
             for u, v, data in G.edges(data=True)]
    return {'nodes': nodes, 'edges': edges}


def edge_set(graph_json: dict) -> set:
    return {(edge['source'], edge['target'], edge['mode']) for edge in graph_json['edges']}


def derive(seed: int, steps: int = 9, weights: dict | None = None,
           environment_biomes: bool = True, encounter_biomes: bool = True) -> dict:
    """Generate a graph and record every stage and production as a frame.

    Each frame has `title`, `kind` ('seed', 'production', 'biomes'), `production`
    (name or null), `graph`, and the changes against the previous frame:
    `added_nodes`, `added_edges`, `removed_edges` ([source, target, mode]) and
    `changed_nodes` (ids whose attributes changed).
    `archetypes` maps each archetype id used in the frames to its `name`,
    `status` and `play_pattern`, for the GUI tooltip.
    """
    weights = dict(weights) if weights is not None else {name: 1 for name in PRODUCTIONS}
    frames = []

    def record(G, title, kind, production=None):
        graph = graph_to_json(G)
        previous = frames[-1]['graph'] if frames else {'nodes': [], 'edges': []}
        previous_nodes = {node['id']: node for node in previous['nodes']}
        frames.append({
            'title': title,
            'kind': kind,
            'production': production,
            'graph': graph,
            'added_nodes': [node['id'] for node in graph['nodes'] if node['id'] not in previous_nodes],
            'changed_nodes': [node['id'] for node in graph['nodes']
                              if node['id'] in previous_nodes and previous_nodes[node['id']] != node],
            'added_edges': sorted(map(list, edge_set(graph) - edge_set(previous))),
            'removed_edges': sorted(map(list, edge_set(previous) - edge_set(graph))),
        })

    stage_titles = iter(['Seed graph', None]
                        + (['Environment biomes'] if environment_biomes else [])
                        + (['Encounter biomes'] if encounter_biomes else []))

    def on_stage(G, _label_tags):
        title = next(stage_titles)
        if title is not None:  # the stage after productions repeats the last production frame
            record(G, title, 'seed' if title == 'Seed graph' else 'biomes')

    def on_step(G, production):
        record(G, f'Step {sum(frame["kind"] == "production" for frame in frames) + 1}: {production}',
               'production', production)

    G = generate(seed, steps, on_stage, weights=weights, environment_biomes=environment_biomes,
                 encounter_biomes=encounter_biomes, on_step=on_step)
    params = {'steps': steps, 'weights': weights, 'environment_biomes': environment_biomes,
              'encounter_biomes': encounter_biomes}
    used = {node['archetype'] for frame in frames for node in frame['graph']['nodes'] if 'archetype' in node}
    return {
        'schema': SCHEMA,
        'seed': seed,
        'params': params,
        'productions_applied': G.graph['productions_applied'],
        'frames': frames,
        'archetypes': {archetype_id: {'name': ARCHETYPES.by_id[archetype_id].label,
                                      'status': ARCHETYPES.by_id[archetype_id].status,
                                      'play_pattern': ARCHETYPES.by_id[archetype_id].play_pattern}
                       for archetype_id in sorted(used)},
        'export': {'schema': SCHEMA, 'seed': seed, 'params': params, **graph_to_json(G)},
    }
