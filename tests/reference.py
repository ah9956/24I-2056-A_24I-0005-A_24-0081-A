"""Independent reference solutions for the tests.

Nothing here imports the engine. These are the slowest, most obvious exact
methods, so a bug in the engine is unlikely to be repeated here.
"""
from itertools import combinations, permutations


def knapsack(items, W):
    """items: (id, weight, value). Plain enumeration of every subset."""
    best = 0
    n = len(items)
    for mask in range(1 << n):
        w = v = 0
        for i in range(n):
            if mask >> i & 1:
                w += items[i][1]
                v += items[i][2]
        if w <= W and v > best:
            best = v
    return best


def interval_opt(windows):
    """Best (count, value) over all compatible subsets, by enumeration."""
    n = len(windows)
    bc = bv = 0
    for mask in range(1 << n):
        sel = sorted((windows[i] for i in range(n) if mask >> i & 1), key=lambda w: w[1])
        if all(a[2] <= b[1] for a, b in zip(sel, sel[1:])):
            bc = max(bc, len(sel))
            bv = max(bv, sum(w[3] for w in sel))
    return bc, bv


def all_occurrences(text, p):
    return [i for i in range(len(text) - len(p) + 1) if text[i:i + len(p)] == p]


def levenshtein(a, b):
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def go(i, j):
        if i == 0:
            return j
        if j == 0:
            return i
        return min(go(i - 1, j) + 1, go(i, j - 1) + 1, go(i - 1, j - 1) + (a[i - 1] != b[j - 1]))
    return go(len(a), len(b))


def huffman_cost(freqs):
    import heapq   # library used only as an independent check
    h = list(freqs)
    if len(h) == 1:
        return h[0]
    heapq.heapify(h)
    cost = 0
    while len(h) > 1:
        a = heapq.heappop(h)
        b = heapq.heappop(h)
        cost += a + b
        heapq.heappush(h, a + b)
    return cost


def shortest_paths(V, arcs, src):
    """arcs: (u, v, w). Bellman-Ford written again from scratch."""
    INF = float("inf")
    d = [INF] * V
    d[src] = 0
    for _ in range(V):
        for u, v, w in arcs:
            if d[u] + w < d[v]:
                d[v] = d[u] + w
    return d


def mst_cost(V, edges, src=0):
    """edges: (u, v, cost). Prim on an adjacency matrix, O(V^2)."""
    INF = float("inf")
    adj = {}
    for u, v, c in edges:
        adj[(u, v)] = min(adj.get((u, v), INF), c)
        adj[(v, u)] = min(adj.get((v, u), INF), c)
    seen = {src}
    total = 0
    # restrict to the component of src
    comp = {src}
    stack = [src]
    while stack:
        x = stack.pop()
        for (a, b) in adj:
            if a == x and b not in comp:
                comp.add(b)
                stack.append(b)
    while len(seen) < len(comp):
        best = None
        for (a, b), c in adj.items():
            if a in seen and b not in seen and (best is None or c < best[0]):
                best = (c, b)
        total += best[0]
        seen.add(best[1])
    return total


def chain_cost(d):
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def go(i, j):
        if i == j:
            return 0
        return min(go(i, k) + go(k + 1, j) + d[i - 1] * d[k] * d[j] for k in range(i, j))
    return go(1, len(d) - 1)


def rod(price):
    L = len(price) - 1
    best = [0] * (L + 1)
    for n in range(1, L + 1):
        best[n] = max(price[j] + best[n - j] for j in range(1, n + 1))
    return best[L]


def tsp(pts):
    n = len(pts)
    best = None
    for perm in permutations(range(1, n)):
        o = (0,) + perm
        L = sum(abs(pts[o[i]][0] - pts[o[(i + 1) % n]][0]) + abs(pts[o[i]][1] - pts[o[(i + 1) % n]][1]) for i in range(n))
        best = L if best is None or L < best else best
    return best


def min_cover(n, edges):
    for size in range(n + 1):
        for comb in combinations(range(n), size):
            s = set(comb)
            if all(u in s or v in s for u, v in edges):
                return size


def closest(pts):
    best = None
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            a, b = pts[i], pts[j]
            d = (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
            t = (d, min(a[0], b[0]), max(a[0], b[0]))
            best = t if best is None or t < best else best
    return best
