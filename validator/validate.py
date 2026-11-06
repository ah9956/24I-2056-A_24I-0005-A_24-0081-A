# LIFELINE validator (Iteration 1)
# reads cases.xlsx and recomputes everything itself, it does not trust any stored field
#
#   python3 validator/validate.py cases.xlsx
#   python3 validator/validate.py cases.xlsx --tests validator/tests     (also checks the broken copies)
#
# files in validator/tests hold one case each, so for them we skip the "exactly 50 cases"
# rule and the variety rules (those need all 50 cases together)

import sys
import os
import itertools
import heapq
from collections import deque, Counter
from fractions import Fraction
from bisect import bisect_left, bisect_right
from openpyxl import load_workbook

ALPHA = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")

SHEETS = [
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


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def all_ints(row):
    return all(is_int(x) for x in row)


def get_range(tier, key, no):
    # trap cases change some ranges
    if no == 46 and key == "crates":
        return (1500, 3000)
    if no == 47 and key == "crates":
        return (12, 60)
    if no == 48 and key == "V":
        return (1500, 3000)
    if no == 49 and key == "log":
        return (50000, 100000)
    t = "L" if tier == "X" else tier
    return RANGES[t][key]


def right_tier(no):
    if no <= 19:
        return "S"
    if no <= 39:
        return "M"
    if no <= 45:
        return "L"
    return "X"


def inside(x, lohi):
    return lohi[0] <= x <= lohi[1]


# ------------------------------------------------------------ small algorithms used for checking

def build_adj(V, roads, closed=None):
    adj = [[] for _ in range(V)]
    for r in roads:
        if closed and r[0] in closed:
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


def dijkstra(V, adj, pen, src):
    INF = float("inf")
    d = [INF] * V
    d[src] = 0
    pq = [(0, src)]
    while pq:
        du, u = heapq.heappop(pq)
        if du > d[u]:
            continue
        for v, m in adj[u]:
            if du + m + pen[v] < d[v]:
                d[v] = du + m + pen[v]
                heapq.heappush(pq, (d[v], v))
    return d


def fewest_cost(V, adj, pen, src):
    dist, order = bfs(V, adj, src)
    best = [float("inf")] * V
    best[src] = 0
    for u in order:
        for v, m in adj[u]:
            if dist[v] == dist[u] + 1 and best[u] + m + pen[v] < best[v]:
                best[v] = best[u] + m + pen[v]
    return best


def knap(items, cap):
    dp = [0] * (cap + 1)
    for w, v in items:
        for x in range(cap, w - 1, -1):
            if dp[x - w] + v > dp[x]:
                dp[x] = dp[x - w] + v
    return dp[cap]


def greedy(items, cap):
    order = sorted(range(len(items)), key=lambda i: (Fraction(-items[i][1], items[i][0]), i))
    left = cap
    tot = 0
    for i in order:
        if items[i][0] <= left:
            left -= items[i][0]
            tot += items[i][1]
    return tot


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            x = prev[j - 1] + (0 if a[i - 1] == b[j - 1] else 1)
            y = prev[j] + 1
            z = cur[j - 1] + 1
            cur[j] = min(x, y, z)
        prev = cur
    return prev[len(b)]


def count_naive(text, p):
    c = 0
    for i in range(len(text) - len(p) + 1):
        if text.startswith(p, i):
            c += 1
    return c


def max_windows(wins):
    # classic earliest finish first
    ws = sorted(wins, key=lambda w: w[1])
    last = -1
    c = 0
    for s, f, v in ws:
        if s >= last:
            c += 1
            last = f
    return c


def max_window_value(wins):
    ws = sorted(wins, key=lambda w: w[1])
    fins = [w[1] for w in ws]
    best = [0] * (len(ws) + 1)
    for i in range(1, len(ws) + 1):
        s, f, v = ws[i - 1]
        j = bisect_right(fins, s, 0, i - 1)
        best[i] = max(best[i - 1], best[j] + v)
    return best[len(ws)]


def drum_dp(prices):
    L = len(prices)
    best = [0] * (L + 1)
    for j in range(1, L + 1):
        for p in range(1, j + 1):
            best[j] = max(best[j], best[j - p] + prices[p - 1])
    return best[L]


def manh(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def held_karp(pts):
    n = len(pts)
    if n == 1:
        return 0
    INF = float("inf")
    dp = {}
    for j in range(1, n):
        dp[(1 << j, j)] = manh(pts[0], pts[j])
    for size in range(2, n):
        for sub in itertools.combinations(range(1, n), size):
            mask = 0
            for x in sub:
                mask |= 1 << x
            for j in sub:
                pm = mask ^ (1 << j)
                b = INF
                for i in sub:
                    if i != j and (pm, i) in dp:
                        b = min(b, dp[(pm, i)] + manh(pts[i], pts[j]))
                dp[(mask, j)] = b
    full = (1 << n) - 2
    return min(dp[(full, j)] + manh(pts[j], pts[0]) for j in range(1, n))


def nn_length(pts):
    n = len(pts)
    used = [False] * n
    used[0] = True
    cur = 0
    total = 0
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
        total += bd
        cur = best
    return total + manh(pts[cur], pts[0])


def min_cover(n, edges):
    for k in range(n + 1):
        for sub in itertools.combinations(range(n), k):
            s = set(sub)
            if all(u in s or v in s for u, v in edges):
                return k
    return n


def monotone(lst):
    up = all(lst[i] <= lst[i + 1] for i in range(len(lst) - 1))
    down = all(lst[i] >= lst[i + 1] for i in range(len(lst) - 1))
    return up or down


def block_coverage(log):
    # best fraction of the log covered by back to back copies of one block of length 1..8
    best = 0
    for p in range(1, 9):
        cnt = Counter(log[i:i + p] for i in range(0, len(log) - p + 1, p))
        blk = cnt.most_common(1)[0][0]
        i = 0
        covered = 0
        while i < len(log):
            if log.startswith(blk, i):
                covered += p
                i += p
            else:
                i += 1
        best = max(best, covered / len(log))
    return best


# ------------------------------------------------------------ loading

def load(path):
    wb = load_workbook(path, read_only=True)
    names = wb.sheetnames
    headers = {}
    data = {}
    for name in names:
        rows = list(wb[name].iter_rows(values_only=True))
        if rows:
            h = list(rows[0])
            while h and h[-1] is None:
                h.pop()
            headers[name] = h
        else:
            headers[name] = []
        data[name] = [list(r)[:len(headers[name])] for r in rows[1:]]
    wb.close()
    return names, headers, data


# ------------------------------------------------------------ one case

def check_case(c, d, info):
    errs = []

    def bad(tag, msg):
        errs.append("%s %s" % (tag, msg))

    cid, seed, no, tier, scen = c[0], c[1], c[2], c[3], c[4]
    if not all_ints([seed, no, scen]) or not isinstance(tier, str) or not isinstance(cid, str):
        bad("V1", "cases row has wrong types")
        return errs
    if cid != "%d-%02d" % (seed, no):
        bad("V1", "case_id %s does not match seed and case_no" % cid)
    if not 0 <= no <= 49:
        bad("V1", "case_no %d outside 0..49" % no)
        return errs
    if tier != right_tier(no):
        bad("V1", "tier is %s but case %d should be %s" % (tier, no, right_tier(no)))
    if scen != (no % 6) + 1:
        bad("V1", "scenario %d should be %d" % (scen, (no % 6) + 1))
    if not all_ints(c[5:]):
        bad("V2", "cases row has a non integer number")
        return errs
    cap, targets, bound, tlen, sn, sk, sv, rtarget = c[5], c[6:9], c[9], c[10], c[11], c[12], c[13], c[14]

    def R(key):
        return get_range(tier, key, no)

    # ---------------- crates
    crates = d["crates"]
    try:
        if not all(all_ints(r[1:]) for r in crates):
            bad("V2", "crates has non integer cells")
        if [r[1] for r in crates] != list(range(1, len(crates) + 1)):
            bad("V3", "crate_id is not 1,2,3,...")
        if not inside(len(crates), R("crates")):
            bad("V2", "%d crates, allowed %s" % (len(crates), R("crates")))
        for r in crates:
            if not (0 <= r[2] <= 4 and 1 <= r[3] <= 20 and 10 <= r[4] <= 100 and 0 <= r[5] <= 999
                    and 10000000 <= r[6] <= 99999999):
                bad("V2", "crate %s has a value out of range" % r[1])
                break
        if len(set(r[6] for r in crates)) != len(crates):
            bad("V3", "serials are not distinct")
        total = sum(r[3] for r in crates)
        if cap < 1 or 10 * cap < total or 10 * cap > 7 * total:
            bad("V2", "capacity %d is not 10%%..70%% of total weight %d" % (cap, total))
        items = [(r[3], r[4]) for r in crates]
        opt = knap(items, cap) if cap >= 0 else 0
        gr = greedy(items, cap) if cap >= 0 else 0
        info["greedy_fails"] = gr < opt
    except Exception as e:
        bad("V2", "crash while checking crates: %r" % e)
        opt = None

    # ---------------- network
    locs = d["locations"]
    roads = d["roads"]
    V = len(locs)
    net_ok = False
    try:
        if [r[1] for r in locs] != list(range(V)):
            bad("V3", "loc_id is not 0..V-1")
        if not inside(V, R("V")):
            bad("V2", "V=%d, allowed %s" % (V, R("V")))
        types = [r[2] for r in locs]
        pen = [r[3] for r in locs]
        for r in locs:
            if r[2] not in ("D", "S", "H", "J") or r[3] not in (0, 1, 2, 4, 6):
                bad("V2", "location %s has bad type or penalty" % r[1])
                break
        if V == 0 or types[0] != "D" or pen[0] != 0:
            bad("V2", "location 0 must be the HQ (type D, penalty 0)")
        if "S" not in types or "H" not in types:
            bad("V2", "need at least one shelter and one hospital")
        E = len(roads)
        if [r[1] for r in roads] != list(range(E)):
            bad("V3", "road_no is not 0..E-1")
        if not (V - 1 <= E <= 3 * V):
            bad("V2", "E=%d not in V-1..3V" % E)
        pairs = set()
        ends_ok = True
        for r in roads:
            if not all_ints(r[1:]):
                bad("V2", "road %s has non integer cells" % r[1])
                ends_ok = False
                break
            if not (0 <= r[2] < V and 0 <= r[3] < V):
                bad("V3", "road %d goes to a location that does not exist" % r[1])
                ends_ok = False
                break
            if not r[2] < r[3]:
                bad("V2", "road %d does not have u < v" % r[1])
            if (r[2], r[3]) in pairs:
                bad("V2", "road pair %d-%d repeated" % (r[2], r[3]))
            pairs.add((r[2], r[3]))
            if not (1 <= r[4] <= 60 and 1 <= r[5] <= 100):
                bad("V2", "road %d minutes or cable out of range" % r[1])
        for t in targets:
            if not (0 < t < V) or types[t] not in ("S", "H"):
                bad("V3", "target %d is not a shelter or hospital (or is the HQ)" % t)
        if len(set(targets)) != 3:
            bad("V3", "targets are not distinct")
        if ends_ok:
            rd = [(r[1], r[2], r[3], r[4]) for r in roads]
            adj = build_adj(V, rd)
            dist, _ = bfs(V, adj, 0)
            if min(dist) < 0:
                bad("V4", "network is not connected before closures")
            else:
                net_ok = True
    except Exception as e:
        bad("V2", "crash while checking network: %r" % e)

    # ---------------- waves
    waves = d["waves"]
    wave_sets = {}
    try:
        for r in waves:
            wave_sets.setdefault(r[1], []).append(r[2])
        W = len(wave_sets)
        if sorted(wave_sets) != list(range(1, W + 1)):
            bad("V3", "wave_no is not 1,2,...")
        if not 2 <= W <= 5:
            bad("V2", "%d waves, allowed 2..5" % W)
        limit = max(1, len(roads) // 4)
        seen = set()
        for w, lst in wave_sets.items():
            if not 1 <= len(lst) <= limit:
                bad("V4", "wave %d has %d roads, limit %d" % (w, len(lst), limit))
            for x in lst:
                if not (is_int(x) and 0 <= x < len(roads)):
                    bad("V3", "wave %d closes road %s that does not exist" % (w, x))
                if x in seen:
                    bad("V4", "road %s is in two waves" % x)
                seen.add(x)
    except Exception as e:
        bad("V4", "crash while checking waves: %r" % e)

    # ---------------- radio
    log = ""
    try:
        parts = d["radio_log"]
        if [r[1] for r in parts] != list(range(1, len(parts) + 1)):
            bad("V5", "log parts are not 1,2,... in order")
        for r in parts:
            if not isinstance(r[2], str):
                bad("V5", "log part %s is not text" % r[1])
                continue
            if len(r[2]) > 10000:
                bad("V5", "log part %s has more than 10000 symbols" % r[1])
            log += r[2]
        if not inside(len(log), R("log")):
            bad("V2", "log length %d, allowed %s" % (len(log), R("log")))
        if not set(log) <= ALPHA:
            bad("V2", "log has symbols outside the 38 symbol alphabet")
        pats = d["radio_patterns"]
        if [r[1] for r in pats] != [0, 1, 2, 3, 4, 5]:
            bad("V5", "need exactly six patterns 0..5")
        occurs = 0
        zero = 0
        for r, L in zip(pats, [2, 4, 8, 12, 20, 40]):
            if not isinstance(r[2], str) or len(r[2]) != L or not set(r[2]) <= ALPHA:
                bad("V5", "pattern %s should be %d symbols of the alphabet" % (r[1], L))
                continue
            real = count_naive(log, r[2])
            if real != r[3]:
                bad("V5", "pattern %s count is %s but real count is %d" % (r[1], r[3], real))
            if real > 0:
                occurs += 1
            else:
                zero += 1
        if occurs < 2 or zero < 1:
            bad("V5", "need at least two patterns that occur and one that does not")
        reps = d["radio_reports"]
        if len(reps) != 1:
            bad("V3", "need exactly one radio_reports row")
        else:
            a, b = reps[0][1], reps[0][2]
            if not isinstance(a, str) or not isinstance(b, str):
                bad("V2", "reports must be text")
            else:
                if not inside(len(a), R("rep")) or not inside(len(b), R("rep")):
                    bad("V2", "report length out of range")
                if not (set(a) | set(b)) <= ALPHA:
                    bad("V2", "report uses symbols outside the alphabet")
                ed = edit_distance(a, b)
                if not (ed <= bound <= len(a) + len(b)):
                    bad("V5", "edit_bound %d but true distance is %d" % (bound, ed))
    except Exception as e:
        bad("V5", "crash while checking radio: %r" % e)

    # ---------------- windows
    wins = d["windows"]
    try:
        if [r[1] for r in wins] != list(range(1, len(wins) + 1)):
            bad("V3", "window_id is not 1,2,...")
        if not inside(len(wins), R("win")):
            bad("V2", "%d windows, allowed %s" % (len(wins), R("win")))
        for r in wins:
            if not all_ints(r[1:]) or not (0 <= r[2] < r[3] <= 1440 and 5 <= r[3] - r[2] <= 480
                                           and 1 <= r[4] <= 100):
                bad("V2", "window %s is out of range" % r[1])
                break
        if len(wins) >= 8:
            starts = Counter(r[2] for r in wins)
            touch = sum(starts[r[3]] for r in wins)
            if touch < 2:
                bad("V2", "need at least two touching window pairs, found %d" % touch)
    except Exception as e:
        bad("V2", "crash while checking windows: %r" % e)

    # ---------------- incidents
    al = d["incidents"]
    try:
        if [r[1] for r in al] != list(range(1, len(al) + 1)):
            bad("V3", "alarm_id is not 1,2,...")
        if not inside(len(al), R("alarms")):
            bad("V2", "%d alarms, allowed %s" % (len(al), R("alarms")))
        if al and al[0][2] != 0:
            bad("V2", "first tick must be 0")
        for i in range(1, len(al)):
            if al[i][2] < al[i - 1][2]:
                bad("V2", "ticks go down at alarm %d" % al[i][1])
                break
        if any(not (1 <= r[3] <= 10) for r in al):
            bad("V2", "priority outside 1..10")
        if tier != "S" and al:
            n = len(al)
            T = al[-1][2] + 1
            if not (12 * T <= 10 * n <= 18 * T):
                bad("V2", "alarms per tick %.3f not in 1.2..1.8" % (n / T))
            ps = set(r[3] for r in al)
            if len(ps) < 6 or 1 not in ps:
                bad("V2", "need at least 6 distinct priorities including 1")
    except Exception as e:
        bad("V2", "crash while checking incidents: %r" % e)

    # ---------------- sites and tour
    sites = d["sites"]
    try:
        n = len(sites)
        if [r[1] for r in sites] != list(range(n)):
            bad("V3", "site_no is not 0..n-1")
        if not inside(n, R("sites")):
            bad("V2", "%d sites, allowed %s" % (n, R("sites")))
        pts = [(r[2], r[3]) for r in sites]
        if any(not (0 <= x <= 999 and 0 <= y <= 999) for x, y in pts):
            bad("V2", "site coordinate outside 0..999")
        if len(set(pts)) != n:
            bad("V2", "two sites are equal")
        tour = d["tour"]
        if [r[1] for r in tour] != list(range(len(tour))):
            bad("V3", "tour steps are not 0..n-1")
        order = [r[2] for r in tour]
        if sorted(order) != list(range(n)) or not order or order[0] != 0:
            bad("V6", "planted tour is not a permutation of all sites starting at 0")
        else:
            L = sum(manh(pts[order[i]], pts[order[(i + 1) % n]]) for i in range(n))
            if L != tlen:
                bad("V6", "tour_length is %d but the planted tour is %d" % (tlen, L))
            if tier in ("L", "X") and tlen > nn_length(pts):
                bad("V6", "planted tour is longer than the nearest neighbour tour")
    except Exception as e:
        bad("V6", "crash while checking tour: %r" % e)

    # ---------------- pipeline and drum
    try:
        dims = d["pipeline_dims"]
        if [r[1] for r in dims] != list(range(len(dims))):
            bad("V3", "pipeline idx is not 0..n")
        if not inside(len(dims) - 1, R("stages")):
            bad("V2", "%d stages, allowed %s" % (len(dims) - 1, R("stages")))
        if any(not (is_int(r[2]) and 2 <= r[2] <= 100) for r in dims):
            bad("V2", "pipeline dim outside 2..100")
        dr = d["drum_prices"]
        if [r[1] for r in dr] != list(range(1, len(dr) + 1)):
            bad("V3", "drum lengths are not 1..L")
        if not inside(len(dr), R("drum")):
            bad("V2", "drum length %d, allowed %s" % (len(dr), R("drum")))
        prices = [r[2] for r in dr]
        if any(not (is_int(p) and 1 <= p <= 500) for p in prices):
            bad("V2", "drum price outside 1..500")
        elif all(prices[j] == prices[0] * (j + 1) for j in range(len(prices))):
            bad("V2", "drum prices are all proportional to length")
    except Exception as e:
        bad("V2", "crash while checking pipeline/drum: %r" % e)

    # ---------------- sensors
    try:
        se = [(r[1], r[2]) for r in d["sensor_edges"]]
        if not inside(sn, R("sensor")):
            bad("V2", "sensor_nodes %d, allowed %s" % (sn, R("sensor")))
        if len(se) < sn - 1:
            bad("V2", "fewer than n-1 sensor edges")
        if len(set(se)) != len(se):
            bad("V2", "repeated sensor edge")
        for u, v in se:
            if not (is_int(u) and is_int(v) and 0 <= u < v < sn):
                bad("V3", "sensor edge %s-%s is not valid" % (u, v))
                break
        cov = [r[1] for r in d["sensor_cover"]]
        if not (2 <= sk and 2 * sk <= sn):
            bad("V2", "sensor_k %d not in 2..n/2" % sk)
        if len(cov) != sk or len(set(cov)) != sk:
            bad("V6", "cover does not have exactly k distinct nodes")
        if any(not (0 <= x < sn) for x in cov):
            bad("V3", "cover node does not exist")
        cs = set(cov)
        if any(u not in cs and v not in cs for u, v in se):
            bad("V6", "planted cover misses an edge")
    except Exception as e:
        bad("V6", "crash while checking sensors: %r" % e)

    # ---------------- safety
    try:
        rules = d["safety_rules"]
        if not inside(sv, R("svars")):
            bad("V2", "safety_vars %d, allowed %s" % (sv, R("svars")))
        if [r[1] for r in rules] != list(range(1, len(rules) + 1)):
            bad("V3", "rule_no is not 1,2,...")
        if not (2 * sv <= len(rules) <= 6 * sv):
            bad("V2", "rules per switch %.2f not in 2.0..6.0" % (len(rules) / sv))
        pl = d["safety_planted"]
        if [r[1] for r in pl] != list(range(1, sv + 1)):
            bad("V3", "safety_planted must list switches 1..safety_vars")
        val = {r[1]: r[2] for r in pl}
        if any(v not in (0, 1) for v in val.values()):
            bad("V6", "planted switch value not 0/1")
        for r in rules:
            lits = r[2:5]
            if any((not is_int(l)) or l == 0 or abs(l) > sv for l in lits) or len(set(abs(l) for l in lits)) != 3:
                bad("V2", "rule %s has bad literals" % r[1])
                continue
            ok = any((l > 0 and val.get(l) == 1) or (l < 0 and val.get(-l) == 0) for l in lits)
            if not ok:
                bad("V6", "planted switches break rule %s" % r[1])
                break
        info["ratio"] = len(rules) / sv if sv else 0
    except Exception as e:
        bad("V6", "crash while checking safety: %r" % e)

    # ---------------- rations
    try:
        ra = d["rations"]
        if [r[1] for r in ra] != list(range(len(ra))):
            bad("V3", "ration items are not 0..n-1")
        if not inside(len(ra), R("rations")):
            bad("V2", "%d rations, allowed %s" % (len(ra), R("rations")))
        if any(not (1 <= r[2] <= 1000) or r[3] not in (0, 1) for r in ra):
            bad("V2", "ration value or planted flag out of range")
        s = sum(r[2] for r in ra if r[3] == 1)
        if rtarget <= 0 or s != rtarget:
            bad("V6", "planted rations add up to %d, target is %d" % (s, rtarget))
    except Exception as e:
        bad("V6", "crash while checking rations: %r" % e)

    # ---------------- claims (tier S only)
    try:
        cl = d["claims"]
        if tier != "S":
            if cl:
                bad("V5", "claims row on a case that is not tier S")
        elif len(cl) != 1:
            bad("V5", "tier S case needs exactly one claims row")
        else:
            cl = cl[0]
            w3 = [(r[2], r[3], r[4]) for r in wins]
            real = [opt, max_windows(w3), max_window_value(w3), drum_dp([r[2] for r in d["drum_prices"]]),
                    held_karp([(r[2], r[3]) for r in sites]),
                    min_cover(sn, [(r[1], r[2]) for r in d["sensor_edges"]])]
            names = ["cargo_opt", "window_count_opt", "window_value_opt", "drum_opt", "tour_opt", "cover_min"]
            for i in range(6):
                if cl[i + 1] != real[i]:
                    bad("V5", "claim %s is %s but the real optimum is %s" % (names[i], cl[i + 1], real[i]))
    except Exception as e:
        bad("V5", "crash while checking claims: %r" % e)

    # ---------------- variety helper (route trap on tier S)
    if net_ok:
        rd = [(r[1], r[2], r[3], r[4]) for r in roads]
        adj = build_adj(V, rd)
        ch = dijkstra(V, adj, pen, 0)
        fw = fewest_cost(V, adj, pen, 0)
        info["route_trap"] = any(fw[t] > ch[t] for t in targets if 0 <= t < V)

    # ---------------- V7 signature rules
    try:
        if no <= 45 and net_ok:
            E = len(roads)
            deg = [0] * V
            for r in roads:
                deg[r[2]] += 1
                deg[r[3]] += 1
            n = len(crates)
            cats = Counter(r[2] for r in crates)
            W = len(wave_sets)
            if scen == 1:
                if not (22 * V <= 20 * E <= 32 * V):
                    bad("V7", "delta flood: average degree %.2f not in 2.2..3.2" % (2 * E / V))
                if 10 * sum(1 for p in pen if p >= 2) < 4 * V:
                    bad("V7", "delta flood: less than 40% of locations have penalty >= 2")
                if W < 3:
                    bad("V7", "delta flood: fewer than 3 waves")
                if 100 * (cats[0] + cats[1]) < 55 * n:
                    bad("V7", "delta flood: food and water below 55%")
            if scen == 2:
                if not (20 * V <= 20 * E <= 26 * V):
                    bad("V7", "earthquake: average degree %.2f not in 2.0..2.6" % (2 * E / V))
                if 100 * (cats[2] + cats[3]) < 45 * n:
                    bad("V7", "earthquake: medicine and tools below 45%")
                if sum(r[3] for r in al) < 6 * len(al):
                    bad("V7", "earthquake: mean priority below 6.0")
            if scen == 3:
                if 4 * types.count("S") < V:
                    bad("V7", "cyclone: shelters below 25%")
                if W < 3:
                    bad("V7", "cyclone: fewer than 3 waves")
                ws = [(r[2], r[3]) for r in wins]
                st = sorted(s for s, f in ws)
                fi = sorted(f for s, f in ws)
                tot = sum(bisect_left(st, f) - bisect_right(fi, s) - 1 for s, f in ws)
                if tot < 2 * len(ws):
                    bad("V7", "cyclone: windows overlap fewer than 2 others on average")
                if len(set(log)) < 30:
                    bad("V7", "cyclone: log uses fewer than 30 symbols")
            if scen == 4:
                if 4 * E < 7 * V:
                    bad("V7", "urban flood: average degree below 3.5")
                if tier in ("M", "L") and al and 10 * len(al) < 15 * (al[-1][2] + 1):
                    bad("V7", "urban flood: fewer than 1.5 alarms per tick")
                if 10 * cats[4] < n:
                    bad("V7", "urban flood: rare crates below 10%")
            if scen == 5:
                if 10 * E > 12 * V:
                    bad("V7", "landslide: average degree above 2.4")
                if max(deg) > 4:
                    bad("V7", "landslide: a location has more than 4 roads")
                rd = [(r[1], r[2], r[3], r[4]) for r in roads]
                dist, _ = bfs(V, build_adj(V, rd), 0)
                if max(dist) < V // 4:
                    bad("V7", "landslide: farthest location only %d roads away" % max(dist))
                if W < 3:
                    bad("V7", "landslide: fewer than 3 waves")
                closed = set()
                for lst in wave_sets.values():
                    closed.update(lst)
                d2, _ = bfs(V, build_adj(V, rd, closed), 0)
                if all(d2[t] >= 0 for t in targets):
                    bad("V7", "landslide: all targets still reachable after every wave")
            if scen == 6:
                if 100 * (cats[2] + cats[1]) < 55 * n:
                    bad("V7", "outbreak: medicine and water below 55%")
                if 2 * sum(1 for r in crates if r[5] <= 300) < n:
                    bad("V7", "outbreak: less than half the crates expire by hour 300")
                if log and 4 * max(Counter(log).values()) < len(log):
                    bad("V7", "outbreak: no symbol is 25% of the log")
    except Exception as e:
        bad("V7", "crash while checking signature rules: %r" % e)

    # ---------------- V8 traps
    try:
        if no == 46:
            vpk = [Fraction(r[4], r[3]) for r in crates]
            fields = [[r[4] for r in crates], [r[3] for r in crates], [r[5] for r in crates],
                      [r[6] for r in crates], vpk]
            m = sum(1 for f in fields if monotone(f))
            if m < 3:
                bad("V8", "dock order trap: only %d of 5 fields are monotone" % m)
        if no == 47:
            items = [(r[3], r[4]) for r in crates]
            g = greedy(items, cap)
            if 10 * g > 6 * opt:
                bad("V8", "best looking crate trap: greedy gets %d of %d (more than 60%%)" % (g, opt))
        if no == 48 and net_ok:
            rd = [(r[1], r[2], r[3], r[4]) for r in roads]
            adj = build_adj(V, rd)
            d0, _ = bfs(V, adj, 0)
            far = d0.index(max(d0))
            d1, _ = bfs(V, adj, far)
            if max(d1) < 500:
                bad("V8", "shortest looks cheapest trap: could not find two locations 500 roads apart")
            ch = dijkstra(V, adj, pen, 0)
            fw = fewest_cost(V, adj, pen, 0)
            if not any(2 * fw[t] >= 3 * ch[t] for t in targets):
                bad("V8", "shortest looks cheapest trap: no target where fewest roads costs 1.5x cheapest")
        if no == 49:
            cov = block_coverage(log)
            if cov < 0.9:
                bad("V8", "near miss trap: best block covers only %.1f%% of the log" % (100 * cov))
            good = 0
            for r in d["radio_patterns"]:
                p = r[2][:-1]
                starts = len(log) - len(r[2]) + 1
                hits = count_naive(log, p) if len(p) > 0 else 0
                # count_naive counts starts up to len(log)-len(p), drop the last one if it is past the limit
                if len(p) > 0 and log.startswith(p, starts):
                    hits -= 1
                if 2 * hits >= starts:
                    good += 1
            if good < 4:
                bad("V8", "near miss trap: only %d patterns are near misses" % good)
    except Exception as e:
        bad("V8", "crash while checking traps: %r" % e)

    return errs


# ------------------------------------------------------------ whole workbook

def validate(path, single=False):
    lines = []
    glob = []
    names, headers, data = load(path)

    want = [s for s, _ in SHEETS]
    if names != want:
        glob.append("V1 sheets are %s, expected the 20 sheets in order" % names)
    for s, h in SHEETS:
        if s in headers and headers[s] != h:
            glob.append("V1 sheet %s header is %s" % (s, headers[s]))
    for s, _ in SHEETS:
        if s not in data:
            data[s] = []
        for i, r in enumerate(data[s]):
            if all(x is None for x in r):
                glob.append("V1 empty row in sheet %s (row %d)" % (s, i + 2))
                break

    cases = data["cases"]
    ids = [r[0] for r in cases]
    if len(set(ids)) != len(ids):
        glob.append("V1 case_ids are not distinct")
    if not single:
        if len(cases) != 50:
            glob.append("V1 there are %d cases, need exactly 50" % len(cases))
        if sorted(r[2] for r in cases if is_int(r[2])) != list(range(50)):
            glob.append("V1 case_no must be 0..49")

    # group by case id and check sort order
    by = {s: {} for s, _ in SHEETS}
    for s, _ in SHEETS:
        prev = None
        for r in data[s]:
            if all(x is None for x in r):
                continue
            by[s].setdefault(r[0], []).append(r)
            if r[0] not in ids:
                glob.append("V3 sheet %s has rows for unknown case %s" % (s, r[0]))
                break
            try:
                key = (ids.index(r[0]), r[1])
                if prev is not None and key < prev:
                    glob.append("V1 sheet %s is not sorted by case_id then %s" % (s, headers[s][1]))
                    break
                prev = key
            except Exception:
                pass

    results = {}
    infos = {}
    for c in cases:
        cid = c[0]
        info = {}
        d = {s: by[s].get(cid, []) for s, _ in SHEETS}
        results[cid] = check_case(c, d, info)
        infos[cid] = (c, info, d)

    # ---- variety rules (need the full set of cases)
    if not single:
        s_cases = [infos[k] for k in infos if infos[k][0][3] == "S"]
        g = sum(1 for c, i, d in s_cases if i.get("greedy_fails"))
        if g < 5:
            glob.append("V7 variety 1: greedy by value per kg fails in only %d tier S cases" % g)
        rt = sum(1 for c, i, d in s_cases if i.get("route_trap"))
        if rt < 5:
            glob.append("V7 variety 2: fewest roads costs more than cheapest in only %d tier S cases" % rt)
        ml = [i.get("ratio", 0) for c, i, d in infos.values() if c[3] in ("M", "L")]
        low = sum(1 for x in ml if x < 3.5)
        mid = sum(1 for x in ml if 3.5 <= x <= 4.8)
        high = sum(1 for x in ml if x > 4.8)
        if any(x < 2.5 or x > 6.0 for x in ml):
            glob.append("V7 variety 3: a tier M/L case has rules per switch outside 2.5..6.0")
        if low < 5 or mid < 8 or high < 5:
            glob.append("V7 variety 3: rule ratio bins are %d/%d/%d, need 5/8/5" % (low, mid, high))
        for s, _ in SHEETS:
            if s in ("cases", "claims"):
                continue
            seen = {}
            for cid, (c, i, d) in infos.items():
                rows = d[s]
                if len(rows) < 8 and s != "radio_log":
                    continue
                if s == "radio_log":
                    key = "".join(str(r[2]) for r in rows)
                    if len(key) < 8:
                        continue
                else:
                    key = tuple(tuple(r[1:]) for r in rows)
                if key in seen:
                    glob.append("V7 variety 4: cases %s and %s have the same %s" % (seen[key], cid, s))
                seen[key] = cid
        lines.append("variety: greedy fails in %d S cases, route trap in %d S cases, "
                     "rule ratio bins %d/%d/%d" % (g, rt, low, mid, high))

    ok = True
    for g in glob:
        lines.append("GLOBAL FAIL " + g)
        ok = False
    for cid in ids:
        if results[cid]:
            ok = False
            lines.append("%s FAIL" % cid)
            for e in results[cid]:
                lines.append("    " + e)
        else:
            lines.append("%s PASS" % cid)
    return ok, lines


def main():
    args = sys.argv[1:]
    if not args:
        print("usage: python3 validator/validate.py cases.xlsx [--tests validator/tests]")
        return
    path = args[0]
    tests = None
    if "--tests" in args:
        tests = args[args.index("--tests") + 1]

    print("=== validating", os.path.basename(path), "===")
    ok, lines = validate(path)
    for l in lines:
        print(l)
    print("RESULT:", "PASS" if ok else "FAIL")

    if tests:
        print()
        print("=== test copies in", tests, "===")
        for f in sorted(os.listdir(tests)):
            if not f.endswith(".xlsx"):
                continue
            ok2, lines2 = validate(os.path.join(tests, f), single=True)
            expect_ok = f.startswith("valid_")
            verdict = "PASS" if ok2 else "REJECTED"
            fine = (ok2 == expect_ok)
            print("--- %s: %s (%s)" % (f, verdict, "as expected" if fine else "NOT EXPECTED"))
            for l in lines2:
                if "FAIL" in l or l.startswith("    "):
                    print("    " + l.strip())


if __name__ == "__main__":
    main()
