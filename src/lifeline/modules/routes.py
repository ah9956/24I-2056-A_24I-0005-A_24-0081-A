"""Module B: route planning on today's map.

The step u -> v costs minutes(u, v) + penalty(v), so costs are directed even
though roads are not. A Graph is built for one day: blocked roads are left out
and the day's minutes and penalties are already applied.

dijkstra          primary, O((V + E) log V) with our own binary heap
bellman_ford      baseline, O(V E), stops early when a pass changes nothing
bfs               fewest-roads route and the reachable set, O(V + E),
                  neighbours visited in ascending id as the statement requires
"""
from ..heap import BinaryHeap
from ..ops import ensure

INF = float("inf")


class Graph:
    def __init__(self, V, roads, penalty, blocked=(), minutes_fn=None):
        """roads: (road_no, u, v, minutes, cable). penalty: list of length V."""
        self.V = V
        self.penalty = penalty
        blocked = set(blocked)
        adj = [[] for _ in range(V)]
        live = []
        for no, u, v, m, cable in roads:
            if no in blocked:
                continue
            if minutes_fn is not None:
                m = minutes_fn(m)
            live.append((no, u, v, m, cable))
            adj[u].append((v, m, no))
            adj[v].append((u, m, no))
        for lst in adj:
            lst.sort()          # ascending neighbour id for the BFS rule
        self.adj = adj
        self.live_roads = live

    def step_cost(self, v, minutes):
        return minutes + self.penalty[v]


def dijkstra(g, src, ops=None):
    ops = ensure(ops)
    V = g.V
    dist = [INF] * V
    parent = [-1] * V
    done = [False] * V
    dist[src] = 0
    h = BinaryHeap()
    h.push((0, src))
    pen = g.penalty
    adj = g.adj
    visited = edges = relax = 0
    while len(h):
        d, u = h.pop()
        if done[u]:
            continue
        done[u] = True
        visited += 1
        for v, m, no in adj[u]:
            edges += 1
            nd = d + m + pen[v]
            relax += 1
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = u
                h.push((nd, v))
    ops.add("nodes_visited", visited)
    ops.add("edges_examined", edges)
    ops.add("relaxations", relax)
    ops.add("queue_ops", h.cmp + h.moves)
    return dist, parent


def bellman_ford(g, src, ops=None):
    ops = ensure(ops)
    V = g.V
    dist = [INF] * V
    parent = [-1] * V
    dist[src] = 0
    # directed arcs, both directions of every live road
    arcs = []
    for no, u, v, m, cable in g.live_roads:
        arcs.append((u, v, m + g.penalty[v]))
        arcs.append((v, u, m + g.penalty[u]))
    relax = 0
    passes = 0
    for _ in range(V - 1):
        passes += 1
        changed = False
        for u, v, w in arcs:
            relax += 1
            du = dist[u]
            if du + w < dist[v]:
                dist[v] = du + w
                parent[v] = u
                changed = True
        if not changed:
            break
    ops.add("relaxations", relax)
    ops.add("passes", passes)
    return dist, parent


def bfs(g, src, ops=None):
    """Level-by-level search. Returns (hops, parent); hops = -1 if unreachable."""
    ops = ensure(ops)
    V = g.V
    hops = [-1] * V
    parent = [-1] * V
    hops[src] = 0
    q = [src]
    head = 0
    edges = 0
    while head < len(q):
        u = q[head]
        head += 1
        for v, m, no in g.adj[u]:
            edges += 1
            if hops[v] < 0:
                hops[v] = hops[u] + 1
                parent[v] = u
                q.append(v)
    ops.add("nodes_visited", len(q))
    ops.add("edges_examined", edges)
    return hops, parent


def path_to(parent, src, dst):
    if dst != src and parent[dst] < 0:
        return None
    p = [dst]
    while p[-1] != src:
        p.append(parent[p[-1]])
        if len(p) > len(parent) + 1:
            raise RuntimeError("parent pointers form a cycle")
    p.reverse()
    return p


def route_cost(g, path):
    """Cost of a path in g. Uses the cheapest live road between consecutive stops."""
    total = 0
    for a, b in zip(path, path[1:]):
        best = None
        for v, m, no in g.adj[a]:
            if v == b and (best is None or m < best):
                best = m
        if best is None:
            raise ValueError(f"no open road between {a} and {b}")
        total += best + g.penalty[b]
    return total


def plan(g, src, dst, ops=None):
    """Everything module B promises for one trip."""
    hops, hpar = bfs(g, src, ops)
    reachable = [v for v in range(g.V) if hops[v] >= 0]
    if hops[dst] < 0:
        return {"reachable": reachable, "route": None, "cost": None,
                "fewest_roads_route": None, "fewest_roads_cost": None}
    dist, par = dijkstra(g, src, ops)
    route = path_to(par, src, dst)
    fr = path_to(hpar, src, dst)
    return {"reachable": reachable, "route": route, "cost": dist[dst],
            "fewest_roads_route": fr, "fewest_roads_cost": route_cost(g, fr)}
