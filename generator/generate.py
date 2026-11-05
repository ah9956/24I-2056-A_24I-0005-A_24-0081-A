# LIFELINE case generator (Iteration 1)
# writes cases.xlsx with 50 cases, everything comes from the group seed + case number
#
# run from the project folder:
#     python3 generator/generate.py --seed 1 --out cases.xlsx
#
# only uses python standard library + openpyxl (openpyxl is only used to write the excel file)

import sys
import math
import random
import itertools
from fractions import Fraction
from collections import deque
from openpyxl import Workbook

GROUP_SEED = 1   # change this to our group number from the group selection sheet

ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"

# (min, max) for every size, per tier. tier X uses the L ranges unless a trap says otherwise
RANGES = {
    "S": {"crates": (8, 20), "V": (6, 12), "log": (200, 500), "rep": (10, 30),
          "win": (8, 20), "alarms": (10, 40), "sites": (5, 9), "stages": (4, 8),
          "drum": (5, 14), "sensor": (6, 14), "svars": (6, 15), "rations": (8, 20)},
    "M": {"crates": (40, 200), "V": (30, 150), "log": (2000, 10000), "rep": (30, 150),
          "win": (50, 300), "alarms": (200, 1000), "sites": (10, 16), "stages": (15, 60),
          "drum": (40, 200), "sensor": (20, 40), "svars": (20, 50), "rations": (24, 40)},
    "L": {"crates": (500, 1500), "V": (500, 2000), "log": (20000, 100000), "rep": (200, 1000),
          "win": (1000, 3000), "alarms": (2000, 5000), "sites": (200, 500), "stages": (100, 300),
          "drum": (500, 2000), "sensor": (100, 400), "svars": (20, 50), "rations": (50, 100)},
}

HEADERS = [
    ("cases", ["case_id", "group_seed", "case_no", "tier", "scenario", "capacity", "target_0",
               "target_1", "target_2", "edit_bound", "tour_length", "sensor_nodes", "sensor_k",
               "safety_vars", "rations_target"]),
    ("crates", ["case_id", "crate_id", "cat", "weight", "value", "expiry", "serial"]),
    ("locations", ["case_id", "loc_id", "type", "penalty"]),
    ("roads", ["case_id", "road_no", "u", "v", "minutes", "cable"]),
    ("waves", ["case_id", "wave_no", "road_no"]),
    ("radio_log", ["case_id", "part", "text"]),
    ("radio_patterns", ["case_id", "pattern_no", "pattern", "count"]),
    ("radio_reports", ["case_id", "report_a", "report_b"]),
    ("windows", ["case_id", "window_id", "start", "finish", "value"]),
    ("incidents", ["case_id", "alarm_id", "tick", "priority"]),
    ("sites", ["case_id", "site_no", "x", "y"]),
    ("tour", ["case_id", "step", "site_no"]),
    ("pipeline_dims", ["case_id", "idx", "dim"]),
    ("drum_prices", ["case_id", "length", "price"]),
    ("sensor_edges", ["case_id", "u", "v"]),
    ("sensor_cover", ["case_id", "node"]),
    ("safety_rules", ["case_id", "rule_no", "lit_1", "lit_2", "lit_3"]),
    ("safety_planted", ["case_id", "switch", "value"]),
    ("rations", ["case_id", "item", "value", "planted"]),
    ("claims", ["case_id", "cargo_opt", "window_count_opt", "window_value_opt", "drum_opt",
                "tour_opt", "cover_min"]),
]


def tier_of(k):
    if k <= 19:
        return "S"
    if k <= 39:
        return "M"
    if k <= 45:
        return "L"
    return "X"


def size(rng, tier, key):
    t = "L" if tier == "X" else tier
    lo, hi = RANGES[t][key]
    return rng.randint(lo, hi)


def rand_text(rng, n):
    return "".join(rng.choice(ALPHA) for _ in range(n))


# ---------------------------------------------------------------- crates

def make_crates(rng, n, sc):
    # how many crates must come from the "important" categories of the story
    if sc == 1:
        group, frac = [0, 1], 0.6      # flood: food and water
    elif sc == 2:
        group, frac = [2, 3], 0.5      # earthquake: medicine and tools
    elif sc == 4:
        group, frac = [4], 0.15        # urban: some rare equipment
    elif sc == 6:
        group, frac = [1, 2], 0.6      # outbreak: water and medicine
    else:
        group, frac = [], 0
    need = math.ceil(frac * n)
    cats = [rng.choice(group) for _ in range(need)]
    cats += [rng.randint(0, 4) for _ in range(n - need)]
    rng.shuffle(cats)

    expiry = [rng.randint(0, 999) for _ in range(n)]
    if sc == 6:
        # supplies spoil, so more than half expire early
        for i in rng.sample(range(n), math.ceil(0.55 * n)):
            expiry[i] = rng.randint(0, 300)

    serials = rng.sample(range(10000000, 100000000), n)
    crates = []
    for i in range(n):
        w = rng.randint(1, 20)
        v = rng.randint(10, 100)
        crates.append([i + 1, cats[i], w, v, expiry[i], serials[i]])
    return crates


def pick_capacity(rng, crates):
    total = sum(c[2] for c in crates)
    lo = max(1, math.ceil(total / 10))
    hi = (7 * total) // 10
    a = max(lo, total * 25 // 100)
    b = min(hi, max(a, total * 50 // 100))
    return rng.randint(a, b)


def greedy_value(crates, cap):
    # take by value per kg (biggest first), skip what does not fit
    order = sorted(crates, key=lambda c: (Fraction(-c[3], c[2]), c[0]))
    left = cap
    val = 0
    for c in order:
        if c[2] <= left:
            left -= c[2]
            val += c[3]
    return val


def knapsack_dp(crates, cap):
    dp = [0] * (cap + 1)
    for c in crates:
        w, v = c[2], c[3]
        for x in range(cap, w - 1, -1):
            if dp[x - w] + v > dp[x]:
                dp[x] = dp[x - w] + v
    return dp[cap]


def knapsack_brute(crates, cap):
    # exhaustive search over all subsets (only cut when the weight is already too much)
    best = [0]
    n = len(crates)

    def rec(i, w, v):
        if v > best[0]:
            best[0] = v
        if i == n:
            return
        c = crates[i]
        if w + c[2] <= cap:
            rec(i + 1, w + c[2], v + c[3])
        rec(i + 1, w, v)

    rec(0, 0, 0)
    return best[0]


def make_monotone_crates(rng, n):
    # trap 46: dock order list, already sorted in value, weight, expiry and serial
    ws = sorted(rng.randint(1, 20) for _ in range(n))
    vs = sorted(rng.randint(10, 100) for _ in range(n))
    ex = sorted(rng.randint(0, 999) for _ in range(n))
    se = sorted(rng.sample(range(10000000, 100000000), n))
    crates = []
    for i in range(n):
        crates.append([i + 1, rng.randint(0, 4), ws[i], vs[i], ex[i], se[i]])
    return crates


def make_greedy_trap_crates(rng, n):
    # trap 47: one tiny crate with the best value per kg, then two big 100 value crates.
    # capacity 40 fits both big ones, but greedy takes the tiny one first and then only one big fits
    items = [(1, 10), (20, 100), (20, 100)]
    for _ in range(n - 3):
        items.append((20, rng.randint(10, 99)))   # value per kg below 5, too heavy after greedy
    rng.shuffle(items)
    crates = []
    for i, (w, v) in enumerate(items):
        crates.append([i + 1, rng.randint(0, 4), w, v, rng.randint(0, 999), 0])
    serials = rng.sample(range(10000000, 100000000), n)
    for i in range(n):
        crates[i][5] = serials[i]
    return crates, 40


# ---------------------------------------------------------------- network

def build_graph(rng, V, sc):
    edges = []
    have = set()
    deg = [0] * V

    def add(u, v):
        if u == v:
            return
        if u > v:
            u, v = v, u
        if (u, v) in have:
            return
        have.add((u, v))
        edges.append((u, v))
        deg[u] += 1
        deg[v] += 1

    # random spanning tree first so the map is connected
    for i in range(1, V):
        if sc == 5:
            # highway along the gorge, mostly join to the previous town
            cands = [j for j in range(max(0, i - 3), i) if deg[j] < 4]
            if not cands:
                cands = [j for j in range(i) if deg[j] < 4]
            if rng.random() < 0.75:
                j = cands[-1]
            else:
                j = rng.choice(cands)
        else:
            j = rng.randrange(i)
        add(i, j)

    if sc == 1:
        f = rng.uniform(1.15, 1.55)
    elif sc == 2:
        f = rng.uniform(1.02, 1.28)
    elif sc == 4:
        f = rng.uniform(1.8, 2.6)
    elif sc == 5:
        f = rng.uniform(1.0, 1.18)
    else:
        f = rng.uniform(1.1, 1.8)
    E = int(V * f)
    E = max(V - 1, min(E, 3 * V, V * (V - 1) // 2))

    tries = 0
    while len(edges) < E and tries < 200000:
        tries += 1
        if sc == 5:
            u = rng.randrange(V)
            v = u + rng.randint(1, 3)
            if v >= V or deg[u] >= 4 or deg[v] >= 4:
                continue
            add(u, v)
        else:
            add(rng.randrange(V), rng.randrange(V))
    rng.shuffle(edges)
    return edges


def make_penalties(rng, V, sc):
    pen = [0] * V
    for i in range(1, V):
        pen[i] = rng.choice([0, 0, 1, 1, 2, 4, 6])
    if sc == 1:
        # flooded delta, lots of places are hard to get into
        for i in rng.sample(range(1, V), min(V - 1, math.ceil(0.45 * V))):
            pen[i] = rng.choice([2, 4, 6])
    return pen


def make_types(rng, V, sc):
    types = ["D"] + ["J"] * (V - 1)
    ids = list(range(1, V))
    rng.shuffle(ids)
    ns = math.ceil(0.3 * V) if sc == 3 else 2
    for i in ids[:ns]:
        types[i] = "S"
    for i in ids[ns:ns + 2]:
        types[i] = "H"
    for i in ids[ns + 2:]:
        types[i] = rng.choice(["S", "H", "J", "J", "J", "D"])
    return types


def adj_list(V, roads, blocked=None):
    adj = [[] for _ in range(V)]
    for r in roads:
        if blocked and r[0] in blocked:
            continue
        adj[r[1]].append((r[2], r[3]))
        adj[r[2]].append((r[1], r[3]))
    return adj


def bfs(V, adj, src):
    dist = [-1] * V
    dist[src] = 0
    q = deque([src])
    order = []
    while q:
        u = q.popleft()
        order.append(u)
        for v, _ in adj[u]:
            if dist[v] == -1:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist, order


def cheapest(V, adj, pen, src):
    import heapq
    INF = float("inf")
    d = [INF] * V
    d[src] = 0
    pq = [(0, src)]
    while pq:
        du, u = heapq.heappop(pq)
        if du > d[u]:
            continue
        for v, m in adj[u]:
            nd = du + m + pen[v]
            if nd < d[v]:
                d[v] = nd
                heapq.heappush(pq, (nd, v))
    return d


def fewest_road_cost(V, adj, pen, src):
    # cheapest cost among the routes that use the fewest roads
    dist, order = bfs(V, adj, src)
    INF = float("inf")
    best = [INF] * V
    best[src] = 0
    for u in order:
        for v, m in adj[u]:
            if dist[v] == dist[u] + 1 and best[u] + m + pen[v] < best[v]:
                best[v] = best[u] + m + pen[v]
    return best


def route_trap_holds(V, roads, pen, targets):
    adj = adj_list(V, roads)
    c = cheapest(V, adj, pen, 0)
    f = fewest_road_cost(V, adj, pen, 0)
    for t in targets:
        if f[t] > c[t]:
            return True
    return False


def make_waves(rng, E, nw, first=None, avoid=None):
    limit = max(1, E // 4)
    pool = list(range(E))
    rng.shuffle(pool)
    if avoid:
        pool = [r for r in pool if r not in avoid]
    waves = []
    if first is not None:
        waves.append(sorted(first))
        pool = [r for r in pool if r not in first]
    while len(waves) < nw:
        s = rng.randint(1, limit)
        s = min(s, len(pool) - (nw - len(waves) - 1))
        waves.append(sorted(pool[:s]))
        pool = pool[s:]
    rng.shuffle(waves)
    return waves


def network_ok(V, roads, pen, types, waves, targets, sc):
    E = len(roads)
    deg = [0] * V
    for r in roads:
        deg[r[1]] += 1
        deg[r[2]] += 1
    adj = adj_list(V, roads)
    dist, _ = bfs(V, adj, 0)
    if min(dist) < 0:
        return False
    if sc == 1:
        if not (22 * V <= 20 * E <= 32 * V):
            return False
        if 10 * sum(1 for p in pen if p >= 2) < 4 * V:
            return False
    if sc == 2 and not (20 * V <= 20 * E <= 26 * V):
        return False
    if sc == 3 and 4 * types.count("S") < V:
        return False
    if sc == 4 and 4 * E < 7 * V:
        return False
    if sc == 5:
        if 10 * E > 12 * V or max(deg) > 4:
            return False
        if max(dist) < V // 4:
            return False
        closed = set()
        for w in waves:
            closed.update(w)
        d2, _ = bfs(V, adj_list(V, roads, closed), 0)
        if all(d2[t] >= 0 for t in targets):
            return False
    if sc in (1, 3, 5) and len(waves) < 3:
        return False
    return True


def make_network(rng, tier, sc, want_route_trap):
    for attempt in range(400):
        V = size(rng, tier, "V")
        edges = build_graph(rng, V, sc)
        pen = make_penalties(rng, V, sc)
        types = make_types(rng, V, sc)
        roads = []
        for i, (u, v) in enumerate(edges):
            if sc == 4:
                m = rng.randint(1, 25)       # city blocks are short
            elif sc == 5:
                m = rng.randint(10, 60)      # mountain road is slow
            else:
                m = rng.randint(1, 60)
            roads.append([i, u, v, m, rng.randint(1, 100)])
        E = len(roads)
        nw = rng.randint(3, 5) if sc in (1, 3, 5) else rng.randint(2, 5)

        first = None
        targets = None
        if sc == 5:
            # cut off a dead end community: pick a leaf as a target and close its only road
            deg = [0] * V
            for r in roads:
                deg[r[1]] += 1
                deg[r[2]] += 1
            leaves = [i for i in range(1, V) if deg[i] == 1]
            if not leaves:
                continue
            t = rng.choice(leaves)
            if types[t] not in ("S", "H"):
                types[t] = "S"
            first = [r[0] for r in roads if r[1] == t or r[2] == t]
            others = [i for i in range(1, V) if types[i] in ("S", "H") and i != t]
            if len(others) < 2:
                continue
            targets = [t] + rng.sample(others, 2)
            rng.shuffle(targets)
        else:
            cand = [i for i in range(1, V) if types[i] in ("S", "H")]
            targets = rng.sample(cand, 3)

        waves = make_waves(rng, E, nw, first)
        if not network_ok(V, roads, pen, types, waves, targets, sc):
            continue
        if want_route_trap and attempt < 300 and not route_trap_holds(V, roads, pen, targets):
            continue
        return V, types, pen, roads, waves, targets
    raise Exception("could not build network for scenario %d" % sc)


def make_trap48_network(rng):
    # long chain of 600+ roads plus side branches, and a small gadget near the HQ:
    # HQ - A - T is 2 roads but 60 minutes each, HQ - x1 - x2 - x3 - T is 4 roads of 1 minute
    V = rng.randint(1500, 3000)
    P = rng.randint(600, 800)          # chain nodes 0..P
    A, x1, x2, x3, T = P + 1, P + 2, P + 3, P + 4, P + 5
    edges = []
    mins = []
    for i in range(P):
        edges.append((i, i + 1))
        mins.append(rng.randint(1, 60))
    gadget = [((0, A), 60), ((A, T), 60), ((0, x1), 1), ((x1, x2), 1), ((x2, x3), 1), ((x3, T), 1)]
    for e, m in gadget:
        edges.append(e)
        mins.append(m)
    normal = list(range(P + 1))
    for i in range(T + 1, V):
        j = rng.choice(normal)
        edges.append((j, i))
        mins.append(rng.randint(1, 60))
        normal.append(i)

    types = ["D"] + [rng.choice(["S", "H", "J", "J", "J"]) for _ in range(V - 1)]
    types[T] = "H"
    types[A] = "J"
    pen = [0] + [rng.choice([0, 1, 2, 4, 6]) for _ in range(V - 1)]
    for x in (x1, x2, x3):
        pen[x] = 0
        types[x] = "J"
    # make sure there is at least one S and one more H
    types[V - 1] = "S"
    types[V - 2] = "H"

    order = list(range(len(edges)))
    rng.shuffle(order)
    roads = []
    gadget_roads = set()
    for no, idx in enumerate(order):
        u, v = edges[idx]
        if u > v:
            u, v = v, u
        roads.append([no, u, v, mins[idx], rng.randint(1, 100)])
        if idx >= P and idx < P + 6:
            gadget_roads.add(no)
    cand = [i for i in range(1, V) if types[i] in ("S", "H") and i != T]
    targets = [T] + rng.sample(cand, 2)
    waves = make_waves(rng, len(roads), rng.randint(2, 5), None, gadget_roads)
    return V, types, pen, roads, waves, targets


# ---------------------------------------------------------------- radio

def count_occ(text, p):
    c = 0
    i = text.find(p)
    while i != -1:
        c += 1
        i = text.find(p, i + 1)
    return c


def make_log(rng, n, sc):
    while True:
        out = []
        if sc == 6:
            # beacons repeat the same thing again and again
            dom = rng.choice(ALPHA)
            beacon = rand_text(rng, 6)
            while len(out) < n:
                r = rng.random()
                if r < 0.45:
                    out.append(dom)
                elif r < 0.52:
                    out.extend(beacon)
                else:
                    out.append(rng.choice(ALPHA))
        else:
            calls = [rand_text(rng, rng.randint(3, 8)) for _ in range(5)]
            while len(out) < n:
                if sc != 3 and rng.random() < 0.08:
                    out.extend(calls[rng.randrange(5)])
                else:
                    out.append(rng.choice(ALPHA))   # cyclone radio is pure noise
        log = "".join(out[:n])
        if sc == 3 and len(set(log)) < 30:
            continue
        if sc == 6:
            top = max(log.count(ch) for ch in set(log))
            if 4 * top < len(log):
                continue
        return log


def make_patterns(rng, log):
    while True:
        pats = []
        for L in [2, 4, 8, 12, 20, 40]:
            if L <= 8 or (L == 12 and rng.random() < 0.5):
                i = rng.randrange(len(log) - L + 1)
                pats.append(log[i:i + L])
            else:
                pats.append(rand_text(rng, L))
        counts = [count_occ(log, p) for p in pats]
        if sum(1 for c in counts if c > 0) >= 2 and 0 in counts:
            return pats, counts


def make_trap49_log(rng):
    # almost all "A", with a few noisy bursts that start with "B"
    n = rng.randint(50000, 100000)
    noise_total = n * 4 // 100
    chunks = 20
    clen = noise_total // chunks
    log = []
    gap = (n - noise_total) // (chunks + 1)
    for c in range(chunks):
        log.append("A" * gap)
        log.append("B" + "".join(rng.choice(ALPHA[1:]) for _ in range(clen - 1)))
    log.append("A" * (n - sum(len(x) for x in log)))
    log = "".join(log)
    pats = ["A" * (L - 1) + "B" for L in [2, 4, 8, 12, 20]] + ["A" * 39 + "C"]
    counts = [count_occ(log, p) for p in pats]
    return log, pats, counts


def make_reports(rng, lo, hi):
    while True:
        la = rng.randint(lo, hi)
        a = [rng.choice(ALPHA) for _ in range(la)]
        b = a[:]
        ops = rng.randint(1, max(1, la // 5))
        for _ in range(ops):
            t = rng.randint(0, 2)
            if t == 0:
                b.insert(rng.randint(0, len(b)), rng.choice(ALPHA))
            elif t == 1 and len(b) > 1:
                del b[rng.randrange(len(b))]
            else:
                b[rng.randrange(len(b))] = rng.choice(ALPHA)
        if lo <= len(b) <= hi:
            # every edit we did costs 1, so ops is always >= the real distance
            return "".join(a), "".join(b), ops


# ---------------------------------------------------------------- windows

def overlap_counts(wins):
    from bisect import bisect_left, bisect_right
    starts = sorted(w[1] for w in wins)
    fins = sorted(w[2] for w in wins)
    res = []
    for w in wins:
        a = bisect_left(starts, w[2])     # windows that start before I finish
        b = bisect_right(fins, w[1])      # windows that finished before I started
        res.append(a - b - 1)
    return res


def make_windows(rng, n, sc):
    while True:
        wins = []
        if sc == 3:
            span = min(1300, max(60, 3 * n))
            base = rng.randint(0, 1440 - span - 90)
        for i in range(n):
            if sc == 3:
                d = rng.randint(15, 90)
                s = base + rng.randint(0, span)
            else:
                d = rng.randint(5, 480)
                s = rng.randint(0, 1440 - d)
            wins.append([i + 1, s, s + d, rng.randint(1, 100)])
        # make two touching pairs (one finishes exactly when the next starts)
        for a, b in [(0, 1), (2, 3)]:
            if b >= n:
                break
            da = wins[a][2] - wins[a][1]
            db = wins[b][2] - wins[b][1]
            s = wins[a][1]
            if s + da + db > 1440:
                s = 1440 - da - db
            wins[a][1], wins[a][2] = s, s + da
            wins[b][1], wins[b][2] = s + da, s + da + db
        if sc == 3 and sum(overlap_counts(wins)) < 2 * n:
            continue
        return wins


def windows_brute(wins):
    # try every set of compatible windows (touching is fine)
    ws = sorted(wins, key=lambda w: (w[1], w[2]))
    n = len(ws)
    best_c = [0]
    best_v = [0]

    def rec(i, last_finish, c, v):
        if c > best_c[0]:
            best_c[0] = c
        if v > best_v[0]:
            best_v[0] = v
        for j in range(i, n):
            if ws[j][1] >= last_finish:
                rec(j + 1, ws[j][2], c + 1, v + ws[j][3])

    rec(0, -1, 0, 0)
    return best_c[0], best_v[0]


# ---------------------------------------------------------------- alarms

def make_incidents(rng, n, sc, tier):
    while True:
        if tier == "S":
            rate = rng.uniform(1.0, 2.0)
        elif sc == 4:
            rate = rng.uniform(1.55, 1.75)
        else:
            rate = rng.uniform(1.25, 1.75)
        T = max(1, round(n / rate))
        ticks = [0, T - 1]
        if sc == 2:
            # bursts after each aftershock
            shocks = [rng.randint(0, T - 1) for _ in range(rng.randint(3, 6))]
            for _ in range(n - 2):
                if rng.random() < 0.6:
                    ticks.append(min(T - 1, rng.choice(shocks) + rng.randint(0, 3)))
                else:
                    ticks.append(rng.randint(0, T - 1))
        else:
            ticks += [rng.randint(0, T - 1) for _ in range(n - 2)]
        ticks.sort()
        pr = []
        for i in range(n):
            if sc == 2:
                p = rng.randint(5, 10) if rng.random() < 0.85 else rng.randint(1, 4)
            else:
                p = rng.randint(1, 10)
            pr.append(p)
        if tier != "S":
            for j, i in enumerate(rng.sample(range(n), 6)):
                pr[i] = j + 1
        ok = True
        if tier != "S":
            if not (12 * T <= 10 * n <= 18 * T):
                ok = False
            if len(set(pr)) < 6 or 1 not in pr:
                ok = False
            if sc == 4 and 10 * n < 15 * T:
                ok = False
        if sc == 2 and sum(pr) < 6 * n:
            ok = False
        if ok:
            return [[i + 1, ticks[i], pr[i]] for i in range(n)]


# ---------------------------------------------------------------- sites and tour

def make_sites(rng, n):
    seen = set()
    pts = []
    while len(pts) < n:
        p = (rng.randint(0, 999), rng.randint(0, 999))
        if p not in seen:
            seen.add(p)
            pts.append(p)
    return pts


def manh(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def tour_len(pts, tour):
    s = 0
    for i in range(len(tour)):
        s += manh(pts[tour[i]], pts[tour[(i + 1) % len(tour)]])
    return s


def nn_tour(pts):
    n = len(pts)
    used = [False] * n
    used[0] = True
    tour = [0]
    cur = 0
    for _ in range(n - 1):
        best = -1
        bd = None
        for j in range(n):
            if not used[j]:
                d = manh(pts[cur], pts[j])
                if bd is None or d < bd:
                    bd = d
                    best = j
        used[best] = True
        tour.append(best)
        cur = best
    return tour


def tour_brute(pts):
    n = len(pts)
    best = None
    for perm in itertools.permutations(range(1, n)):
        L = tour_len(pts, [0] + list(perm))
        if best is None or L < best:
            best = L
    return best


# ---------------------------------------------------------------- drum

def make_drum(rng, L):
    while True:
        r = rng.uniform(1.0, 6.0)
        prices = [min(500, max(1, int(j * r * rng.uniform(0.6, 1.4)))) for j in range(1, L + 1)]
        if any(prices[j - 1] != prices[0] * j for j in range(1, L + 1)):
            return prices


def drum_brute(prices, L):
    # go through every way of writing L as a sum of piece lengths
    best = [0]

    def rec(left, maxp, val):
        if left == 0:
            if val > best[0]:
                best[0] = val
            return
        for p in range(min(left, maxp), 0, -1):
            rec(left - p, p, val + prices[p - 1])

    rec(L, L, 0)
    return best[0]


# ---------------------------------------------------------------- sensors

def make_sensor(rng, n):
    k = rng.randint(2, n // 2)
    C = rng.sample(range(n), k)
    cset = set(C)
    edges = set()
    for v in range(n):
        if v in cset:
            continue
        for c in rng.sample(C, rng.randint(1, min(2, k))):
            edges.add((min(v, c), max(v, c)))
    for _ in range(rng.randint(k - 1, 2 * k)):
        a, b = rng.sample(C, 2)
        edges.add((min(a, b), max(a, b)))
    while len(edges) < n - 1:
        c = rng.choice(C)
        v = rng.randrange(n)
        if v != c:
            edges.add((min(v, c), max(v, c)))
    return k, sorted(C), sorted(edges)


def cover_brute(n, edges):
    for k in range(0, n + 1):
        for sub in itertools.combinations(range(n), k):
            s = set(sub)
            if all(u in s or v in s for u, v in edges):
                return k
    return n


# ---------------------------------------------------------------- safety and rations

def make_safety(rng, m, ratio):
    R = round(ratio * m)
    planted = [rng.randint(0, 1) for _ in range(m)]
    rules = []
    for _ in range(R):
        vs = rng.sample(range(1, m + 1), 3)
        lits = [v if rng.random() < 0.5 else -v for v in vs]
        ok = False
        for l in lits:
            if (l > 0 and planted[l - 1] == 1) or (l < 0 and planted[-l - 1] == 0):
                ok = True
        if not ok:
            j = rng.randrange(3)
            lits[j] = -lits[j]     # flip one literal so the planted switches satisfy it
        rules.append(lits)
    return rules, planted


def make_rations(rng, n):
    vals = [rng.randint(1, 1000) for _ in range(n)]
    pick = set(rng.sample(range(n), rng.randint(2, max(2, n // 2))))
    target = sum(vals[i] for i in pick)
    return vals, pick, target


# ---------------------------------------------------------------- one case

def generate_case(seed, k):
    rng = random.Random(seed * 1000 + k)
    tier = tier_of(k)
    scenario = (k % 6) + 1
    sc = scenario if k <= 45 else 0      # trap cases do not have to follow the story rules
    cid = "%d-%02d" % (seed, k)
    out = {name: [] for name, _ in HEADERS}

    # crates
    if k == 46:
        crates = make_monotone_crates(rng, rng.randint(1500, 3000))
        cap = pick_capacity(rng, crates)
    elif k == 47:
        crates, cap = make_greedy_trap_crates(rng, rng.randint(12, 20))
    else:
        n = size(rng, tier, "crates")
        for attempt in range(60):
            crates = make_crates(rng, n, sc)
            cap = pick_capacity(rng, crates)
            # tier S: we want greedy by value per kg to fail as often as we can
            if tier != "S" or greedy_value(crates, cap) < knapsack_dp(crates, cap):
                break

    # network
    if k == 48:
        V, types, pen, roads, waves, targets = make_trap48_network(rng)
    else:
        V, types, pen, roads, waves, targets = make_network(rng, tier, sc, tier == "S")

    # radio
    if k == 49:
        log, pats, counts = make_trap49_log(rng)
    else:
        log = make_log(rng, size(rng, tier, "log"), sc)
        pats, counts = make_patterns(rng, log)
    t = "L" if tier == "X" else tier
    rep_a, rep_b, bound = make_reports(rng, *RANGES[t]["rep"])

    wins = make_windows(rng, size(rng, tier, "win"), sc)
    alarms = make_incidents(rng, size(rng, tier, "alarms"), sc, tier)

    pts = make_sites(rng, size(rng, tier, "sites"))
    tour = nn_tour(pts)
    tlen = tour_len(pts, tour)

    stages = size(rng, tier, "stages")
    dims = [rng.randint(2, 100) for _ in range(stages + 1)]

    L = size(rng, tier, "drum")
    prices = make_drum(rng, L)

    sn = size(rng, tier, "sensor")
    sk, cover, sedges = make_sensor(rng, sn)

    m = size(rng, tier, "svars")
    if 20 <= k <= 45:
        b = k % 3
        if b == 0:
            ratio = rng.uniform(2.6, 3.4)
        elif b == 1:
            ratio = rng.uniform(3.6, 4.7)
        else:
            ratio = rng.uniform(4.9, 5.9)
    else:
        ratio = rng.uniform(2.0, 6.0)
    rules, planted = make_safety(rng, m, ratio)

    rv, rpick, rtarget = make_rations(rng, size(rng, tier, "rations"))

    # ---- rows
    out["cases"].append([cid, seed, k, tier, scenario, cap, targets[0], targets[1], targets[2],
                         bound, tlen, sn, sk, m, rtarget])
    for c in crates:
        out["crates"].append([cid] + c)
    for i in range(V):
        out["locations"].append([cid, i, types[i], pen[i]])
    for r in sorted(roads):
        out["roads"].append([cid] + r)
    for wno, w in enumerate(waves):
        for r in w:
            out["waves"].append([cid, wno + 1, r])
    for p in range(0, len(log), 10000):
        out["radio_log"].append([cid, p // 10000 + 1, log[p:p + 10000]])
    for i in range(6):
        out["radio_patterns"].append([cid, i, pats[i], counts[i]])
    out["radio_reports"].append([cid, rep_a, rep_b])
    for w in wins:
        out["windows"].append([cid] + w)
    for a in alarms:
        out["incidents"].append([cid] + a)
    for i, p in enumerate(pts):
        out["sites"].append([cid, i, p[0], p[1]])
    for i, s in enumerate(tour):
        out["tour"].append([cid, i, s])
    for i, d in enumerate(dims):
        out["pipeline_dims"].append([cid, i, d])
    for j, p in enumerate(prices):
        out["drum_prices"].append([cid, j + 1, p])
    for u, v in sedges:
        out["sensor_edges"].append([cid, u, v])
    for x in cover:
        out["sensor_cover"].append([cid, x])
    for i, r in enumerate(rules):
        out["safety_rules"].append([cid, i + 1] + r)
    for i in range(m):
        out["safety_planted"].append([cid, i + 1, planted[i]])
    for i, v in enumerate(rv):
        out["rations"].append([cid, i, v, 1 if i in rpick else 0])

    if tier == "S":
        wc, wv = windows_brute(wins)
        out["claims"].append([cid, knapsack_brute(crates, cap), wc, wv, drum_brute(prices, L),
                              tour_brute(pts), cover_brute(sn, sedges)])
    return out


def main():
    seed = GROUP_SEED
    path = "cases.xlsx"
    args = sys.argv[1:]
    for i in range(len(args)):
        if args[i] == "--seed":
            seed = int(args[i + 1])
        if args[i] == "--out":
            path = args[i + 1]

    wb = Workbook(write_only=True)
    sheets = {}
    for name, head in HEADERS:
        ws = wb.create_sheet(name)
        ws.append(head)
        sheets[name] = ws

    for k in range(50):
        print("making case", k)
        data = generate_case(seed, k)
        for name, _ in HEADERS:
            for row in data[name]:
                sheets[name].append(row)
    wb.save(path)
    print("wrote", path)


if __name__ == "__main__":
    main()
