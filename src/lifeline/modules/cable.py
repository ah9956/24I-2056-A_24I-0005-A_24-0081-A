"""Module F: network planning (minimum spanning tree on the reachable part).

Only roads that are open today and lie inside the component of the HQ are
used. Both functions return (total_cable, sorted list of road_no).

kruskal   primary, O(E log E): our merge sort plus union-find with path
          halving and union by rank
prim      baseline, O(E log V) with our binary heap
"""
from ..heap import BinaryHeap
from ..ops import ensure
from ..sorting import merge_sort


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))
        self.r = [0] * n
        self.steps = 0
        self.unions = 0

    def find(self, x):
        p = self.p
        while p[x] != x:
            p[x] = p[p[x]]     # path halving
            x = p[x]
            self.steps += 1
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.r[ra] < self.r[rb]:
            ra, rb = rb, ra
        self.p[rb] = ra
        if self.r[ra] == self.r[rb]:
            self.r[ra] += 1
        self.unions += 1
        return True


def component_of(g, src):
    seen = [False] * g.V
    seen[src] = True
    st = [src]
    while st:
        u = st.pop()
        for v, m, no in g.adj[u]:
            if not seen[v]:
                seen[v] = True
                st.append(v)
    return seen


def kruskal(g, src=0, ops=None):
    ops = ensure(ops)
    inside = component_of(g, src)
    edges = [(cable, no, u, v) for no, u, v, m, cable in g.live_roads if inside[u]]
    edges = merge_sort(edges, key=lambda e: (e[0], e[1]), ops=ops)
    uf = UnionFind(g.V)
    need = sum(inside) - 1
    chosen = []
    total = 0
    examined = 0
    for cable, no, u, v in edges:
        examined += 1
        if uf.union(u, v):
            chosen.append(no)
            total += cable
            if len(chosen) == need:
                break
    ops.add("edges_examined", examined)
    ops.add("find_steps", uf.steps)
    ops.add("unions", uf.unions)
    return total, sorted(chosen)


def prim(g, src=0, ops=None):
    ops = ensure(ops)
    cable_of = {no: c for no, u, v, m, c in g.live_roads}
    in_tree = [False] * g.V
    h = BinaryHeap()
    h.push((0, -1, src))
    total = 0
    chosen = []
    examined = 0
    while len(h):
        c, no, u = h.pop()
        if in_tree[u]:
            continue
        in_tree[u] = True
        if no >= 0:
            chosen.append(no)
            total += c
        for v, m, rno in g.adj[u]:
            examined += 1
            if not in_tree[v]:
                h.push((cable_of[rno], rno, v))
    ops.add("edges_examined", examined)
    ops.add("queue_ops", h.cmp + h.moves)
    return total, sorted(chosen)


def check_layout(g, src, chosen):
    """The chosen roads must connect every location reachable from src."""
    inside = component_of(g, src)
    uf = UnionFind(g.V)
    roads = {no: (u, v) for no, u, v, m, c in g.live_roads}
    for no in chosen:
        if no not in roads:
            return False, f"road {no} is blocked or does not exist"
        uf.union(*roads[no])
    root = uf.find(src)
    for v in range(g.V):
        if inside[v] and uf.find(v) != root:
            return False, f"location {v} is not connected"
    if len(chosen) != sum(inside) - 1:
        return False, "layout is not a tree"
    return True, "ok"
