"""Module H: hard planning questions.

Safety rules (3-SAT over switches 1..n)
    dpll            primary: unit propagation + branching on the most
                    frequent variable, exponential worst case
    sat_brute       baseline: all 2^n assignments
Rations (subset sum to an exact target T)
    subset_sum_dp   primary: table over sums, O(n T), pseudo-polynomial
    subset_brute    baseline: all 2^n subsets
Tour (shortest closed Manhattan tour from site 0)
    held_karp       exact, O(n^2 2^n), used for n <= 16
    tsp_brute       baseline exact, (n-1)! orders, n <= 10
    nearest_neighbour + two_opt   heuristic for large n, no guarantee
Sensors (vertex cover with at most k nodes)
    vc_fpt          primary: bounded search tree on k, O(2^k (n + m)) worst
                    case, with a greedy shortcut and kernel rules
    vc_matching     baseline: maximal matching, a 2-approximation
    vc_brute        reference: subsets by size
Every exponential search takes a node budget and reports 'budget' instead
of running forever, so the engine never hangs or guesses.
"""
from itertools import combinations, permutations
from ..ops import ensure


class BudgetExceeded(Exception):
    pass


# ---------------- 3-SAT ----------------

def check_assignment(rules, assign):
    """assign: dict switch -> 0/1 (or list indexed by switch)."""
    for idx, rule in enumerate(rules, 1):
        if not any((assign[abs(l)] == 1) == (l > 0) for l in rule):
            return False, f"rule {idx} is broken"
    return True, "ok"


def dpll(n, rules, ops=None, budget=2_000_000):
    """Returns dict switch -> 0/1, or None if no assignment exists.
    Raises BudgetExceeded after `budget` search nodes."""
    ops = ensure(ops)
    clauses = [list(dict.fromkeys(r)) for r in rules]
    # occurrence lists so propagation only looks at clauses that changed
    occ = {}
    for ci, cl in enumerate(clauses):
        for l in cl:
            occ.setdefault(-l, []).append(ci)   # clauses hurt when l is made false
    val = [0] * (n + 1)          # 0 unassigned, 1 true, -1 false
    trail = []
    nodes = [0]
    checks = [0]

    def lit_val(l):
        v = val[abs(l)]
        return v if l > 0 else -v

    def assign(l):
        val[abs(l)] = 1 if l > 0 else -1
        trail.append(abs(l))

    def propagate(start):
        """start: literals just set true. Returns False on conflict."""
        queue = list(start)
        while queue:
            l = queue.pop()
            for ci in occ.get(l, ()):
                checks[0] += 1
                unassigned = None
                n_un = 0
                sat = False
                for x in clauses[ci]:
                    v = lit_val(x)
                    if v == 1:
                        sat = True
                        break
                    if v == 0:
                        n_un += 1
                        unassigned = x
                if sat:
                    continue
                if n_un == 0:
                    return False
                if n_un == 1:
                    assign(unassigned)
                    queue.append(unassigned)
        return True

    def pick():
        score = {}
        for cl in clauses:
            if any(lit_val(x) == 1 for x in cl):
                continue
            for x in cl:
                if val[abs(x)] == 0:
                    score[x] = score.get(x, 0) + 1
        if not score:
            return None
        return max(score, key=lambda x: (score[x], -abs(x), x > 0))

    def undo(to):
        while len(trail) > to:
            val[trail.pop()] = 0

    def search():
        nodes[0] += 1
        if nodes[0] > budget:
            raise BudgetExceeded()
        lit = pick()
        if lit is None:
            return True
        for choice in (lit, -lit):
            mark = len(trail)
            assign(choice)
            if propagate([choice]) and search():
                return True
            undo(mark)
        return False

    # initial unit clauses (none in the data, but handle them anyway)
    ok = True
    for cl in clauses:
        if len(cl) == 1 and lit_val(cl[0]) != 1:
            if lit_val(cl[0]) == -1:
                ok = False
                break
            assign(cl[0])
            ok = propagate([cl[0]])
            if not ok:
                break
    import sys
    if sys.getrecursionlimit() < 4 * n + 200:
        sys.setrecursionlimit(4 * n + 200)
    res = ok and search()
    ops.add("search_nodes", nodes[0])
    ops.add("verifier_checks", checks[0])
    if not res:
        return None
    return {i: (1 if val[i] == 1 else 0) for i in range(1, n + 1)}


def sat_brute(n, rules, ops=None, limit=26):
    ops = ensure(ops)
    if n > limit:
        raise ValueError("brute force refused: too many switches")
    masks = []
    for r in rules:
        pos = neg = 0
        for l in r:
            if l > 0:
                pos |= 1 << (l - 1)
            else:
                neg |= 1 << (-l - 1)
        masks.append((pos, neg))
    tried = 0
    full = (1 << n) - 1
    for a in range(1 << n):
        tried += 1
        na = full ^ a
        for pos, neg in masks:
            if not (a & pos or na & neg):
                break
        else:
            ops.add("assignments", tried)
            return {i: (a >> (i - 1)) & 1 for i in range(1, n + 1)}
    ops.add("assignments", tried)
    return None


# ---------------- subset sum ----------------

def subset_sum_dp(values, T, ops=None):
    """values: list of (item, value). Returns sorted item list or None."""
    ops = ensure(ops)
    if T < 0:
        return None
    by = [0] * (T + 1)       # by[s] = 1 + index of the item that first reached s
    reach = bytearray(T + 1)
    reach[0] = 1
    cells = 0
    for idx, (item, v) in enumerate(values):
        if v > T:
            continue
        for s in range(T, v - 1, -1):
            if not reach[s] and reach[s - v]:
                reach[s] = 1
                by[s] = idx + 1
        cells += T - v + 1
        if reach[T]:
            break
    ops.add("cells", cells)
    if not reach[T]:
        return None
    s = T
    out = []
    while s > 0:
        i = by[s] - 1
        out.append(values[i][0])
        s -= values[i][1]
    return sorted(out)


def subset_brute(values, T, ops=None, limit=26):
    ops = ensure(ops)
    n = len(values)
    if n > limit:
        raise ValueError("brute force refused")
    vs = [v for _, v in values]
    total = 0
    mask = 0
    for k in range(1 << n):
        if k:
            bit = (k & -k).bit_length() - 1
            mask ^= 1 << bit
            total += vs[bit] if mask >> bit & 1 else -vs[bit]
        if total == T:
            ops.add("subsets", k + 1)
            return sorted(values[i][0] for i in range(n) if mask >> i & 1)
    ops.add("subsets", 1 << n)
    return None


# ---------------- tour ----------------

def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def tour_length(pts, order):
    return sum(manhattan(pts[order[i]], pts[order[(i + 1) % len(order)]]) for i in range(len(order)))


def held_karp(pts, ops=None):
    """pts: list of (x, y), site 0 first. Returns (length, order from 0)."""
    ops = ensure(ops)
    n = len(pts)
    if n == 1:
        return 0, [0]
    if n > 18:
        raise ValueError("Held-Karp refused for n > 18 (memory)")
    m = n - 1
    dist = [[manhattan(pts[i], pts[j]) for j in range(n)] for i in range(n)]
    INF = float("inf")
    FULL = 1 << m
    # dp[mask][j]: shortest path from 0 through mask ending at node j+1
    dp = [[INF] * m for _ in range(FULL)]
    par = [[-1] * m for _ in range(FULL)]
    for j in range(m):
        dp[1 << j][j] = dist[0][j + 1]
    states = 0
    for mask in range(1, FULL):
        row = dp[mask]
        for j in range(m):
            cur = row[j]
            if cur == INF or not (mask >> j & 1):
                continue
            states += 1
            dj = dist[j + 1]
            for k in range(m):
                if mask >> k & 1:
                    continue
                nm = mask | (1 << k)
                c = cur + dj[k + 1]
                if c < dp[nm][k]:
                    dp[nm][k] = c
                    par[nm][k] = j
    best = INF
    last = -1
    for j in range(m):
        c = dp[FULL - 1][j] + dist[j + 1][0]
        if c < best:
            best = c
            last = j
    order = []
    mask = FULL - 1
    while last >= 0:
        order.append(last + 1)
        pj = par[mask][last]
        mask ^= 1 << last
        last = pj
    order.append(0)
    order.reverse()
    ops.add("states", states)
    return best, order


def tsp_brute(pts, ops=None, limit=11):
    ops = ensure(ops)
    n = len(pts)
    if n > limit:
        raise ValueError("brute force refused")
    best = float("inf")
    best_o = None
    cnt = 0
    for perm in permutations(range(1, n)):
        cnt += 1
        o = (0,) + perm
        L = tour_length(pts, o)
        if L < best:
            best = L
            best_o = list(o)
    ops.add("orders", cnt)
    return best, best_o


def nearest_neighbour(pts, ops=None):
    ops = ensure(ops)
    n = len(pts)
    seen = [False] * n
    seen[0] = True
    order = [0]
    cur = 0
    checks = 0
    for _ in range(n - 1):
        best = None
        bi = -1
        cx, cy = pts[cur]
        for j in range(n):
            if not seen[j]:
                checks += 1
                d = abs(cx - pts[j][0]) + abs(cy - pts[j][1])
                if best is None or d < best:
                    best = d
                    bi = j
        seen[bi] = True
        order.append(bi)
        cur = bi
    ops.add("distance_checks", checks)
    return tour_length(pts, order), order


def two_opt(pts, order, ops=None, max_passes=50):
    """Reverse segments while that shortens the tour. Site 0 stays first."""
    ops = ensure(ops)
    o = list(order)
    n = len(o)
    checks = 0
    passes = 0
    improved = True
    while improved and passes < max_passes:
        improved = False
        passes += 1
        for i in range(1, n - 1):
            a, b = pts[o[i - 1]], pts[o[i]]
            dab = abs(a[0] - b[0]) + abs(a[1] - b[1])
            for j in range(i + 1, n):
                c = pts[o[j]]
                d = pts[o[(j + 1) % n]]
                checks += 1
                delta = (abs(a[0] - c[0]) + abs(a[1] - c[1]) + abs(b[0] - d[0]) + abs(b[1] - d[1])
                         - dab - abs(c[0] - d[0]) - abs(c[1] - d[1]))
                if delta < 0:
                    o[i:j + 1] = reversed(o[i:j + 1])
                    improved = True
                    b = pts[o[i]]
                    dab = abs(a[0] - b[0]) + abs(a[1] - b[1])
    ops.add("distance_checks", checks)
    ops.add("passes", passes)
    return tour_length(pts, o), o


def solve_tour(pts, ops=None, exact_limit=13):
    """Exact for small n, otherwise NN + 2-opt. Returns (length, order, exact)."""
    if len(pts) <= exact_limit:
        L, o = held_karp(pts, ops)
        return L, o, True
    L, o = nearest_neighbour(pts, ops)
    L, o = two_opt(pts, o, ops)
    return L, o, False


def check_tour(n, order):
    return sorted(order) == list(range(n)) and order[0] == 0


# ---------------- vertex cover ----------------

def is_cover(edges, cover):
    s = set(cover)
    return all(u in s or v in s for u, v in edges)


def vc_matching(n, edges, ops=None):
    ops = ensure(ops)
    covered = [False] * n
    cover = []
    for u, v in edges:
        ops.add("edges_examined")
        if not covered[u] and not covered[v]:
            covered[u] = covered[v] = True
            cover += [u, v]
    return sorted(cover)


def vc_greedy(n, edges):
    """Repeatedly take a vertex of highest remaining degree, then drop any
    vertex whose edges are all covered by others. Heuristic only."""
    adj = [set() for _ in range(n)]
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)
    deg = [len(a) for a in adj]
    alive = [set(a) for a in adj]
    cover = set()
    left = len(edges)
    while left:
        v = max(range(n), key=lambda x: (deg[x], -x))
        cover.add(v)
        for w in list(alive[v]):
            alive[w].discard(v)
            deg[w] -= 1
            left -= 1
        alive[v].clear()
        deg[v] = 0
    for v in sorted(cover, key=lambda x: len(adj[x])):
        if all(w in cover for w in adj[v]):
            cover.discard(v)
    return sorted(cover)


def vc_fpt(n, edges, k, ops=None, budget=1_000_000, shortcut=True):
    """Returns a cover of size <= k, or None if none exists.
    Raises BudgetExceeded if the search tree passes `budget` nodes.
    With shortcut=True a greedy cover is tried first and returned when it
    already fits in k (any cover of size <= k is a correct answer)."""
    ops = ensure(ops)
    if not edges:
        return []
    if shortcut:
        g = vc_greedy(n, edges)
        if len(g) <= k:
            ops.add("search_nodes", 1)
            return g
    adj = [set() for _ in range(n)]
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)
    nodes = [0]

    def remove(v, removed):
        for w in adj[v]:
            adj[w].discard(v)
        removed.append((v, adj[v]))
        adj[v] = set()

    def restore(removed):
        while removed:
            v, nb = removed.pop()
            adj[v] = nb
            for w in nb:
                adj[w].add(v)

    def solve(k):
        nodes[0] += 1
        if nodes[0] > budget:
            raise BudgetExceeded()
        removed = []
        taken = []
        # reductions: degree-1 vertex -> take its neighbour; degree > k -> take it
        changed = True
        while changed:
            changed = False
            for v in range(n):
                d = len(adj[v])
                if d == 0:
                    continue
                if d > k:
                    if k == 0:
                        restore(removed)
                        return None
                    taken.append(v)
                    remove(v, removed)
                    k -= 1
                    changed = True
                elif d == 1:
                    (w,) = adj[v]
                    if k == 0:
                        restore(removed)
                        return None
                    taken.append(w)
                    remove(w, removed)
                    k -= 1
                    changed = True
        m = sum(len(a) for a in adj) // 2
        if m == 0:
            restore(removed)
            return taken
        if m > k * k:              # Buss kernel bound: max degree <= k here
            restore(removed)
            return None
        v = max(range(n), key=lambda x: len(adj[x]))
        nb = sorted(adj[v])
        # branch 1: v in the cover
        r1 = []
        remove(v, r1)
        sub = solve(k - 1)
        restore(r1)
        if sub is not None:
            restore(removed)
            return taken + [v] + sub
        # branch 2: all neighbours of v in the cover
        if len(nb) <= k:
            r2 = []
            for w in nb:
                remove(w, r2)
            sub = solve(k - len(nb))
            restore(r2)
            if sub is not None:
                restore(removed)
                return taken + nb + sub
        restore(removed)
        return None

    res = solve(k)
    ops.add("search_nodes", nodes[0])
    return None if res is None else sorted(set(res))


def vc_minimum(n, edges, ops=None, budget=1_000_000):
    """Smallest cover, by trying k = matching lower bound upwards."""
    if not edges:
        return []
    lo = len(vc_matching(n, edges)) // 2
    for k in range(lo, n + 1):
        r = vc_fpt(n, edges, k, ops, budget, shortcut=False)
        if r is not None:
            return r
    return None


def vc_brute(n, edges, ops=None, limit=22):
    ops = ensure(ops)
    if n > limit:
        raise ValueError("brute force refused")
    tried = 0
    for size in range(0, n + 1):
        for comb in combinations(range(n), size):
            tried += 1
            s = set(comb)
            if all(u in s or v in s for u, v in edges):
                ops.add("subsets", tried)
                return list(comb)
    return None
