"""All timing experiments. Writes results/results.csv (one row per run).

  python experiments/run_experiments.py            full run (about an hour)
  python experiments/run_experiments.py --quick    small sizes, a few minutes
  python experiments/run_experiments.py --only A1 E1   selected experiments

After this, experiments/analyze.py fits the growth curves and draws plots.
"""
import argparse
import os
import platform
import random
import subprocess
import sys

import harness as Hn
from harness import measure, geometric
from lifeline.modules import inventory as A, routes as B, scheduling as C, equeue as D
from lifeline.modules import radio as E, cable as F, chains as G, hard as H, nearest as I
from lifeline.sorting import merge_sort, quicksort_first_pivot

QUICK = False


def sizes(full, quick):
    return quick if QUICK else full


# ---------------- A ----------------

def exp_A1(rec):
    for n in sizes(geometric(50, 2, 6), [50, 100, 200, 400, 800]):
        items = [(c[0], c[2], c[3]) for c in Hn.pool_crates(n)]
        W = sum(w for _, w, _ in items) * 3 // 10
        dpv = A.knapsack_dp(items, W)[0]
        gv = A.greedy_ratio(items, W)[0]
        measure(rec, "A", "A1", "knapsack_dp", "pooled crates", n, lambda o: A.knapsack_dp(items, W, o),
                size2=W, ops_name="cells", note=f"value {dpv}")
        measure(rec, "A", "A1", "greedy_ratio", "pooled crates", n, lambda o: A.greedy_ratio(items, W, o),
                size2=W, ops_name="key_comparisons", note=f"value {gv} = {100 * gv / dpv:.2f}% of DP")


def exp_A2(rec):
    dnf = False
    for n in sizes([5, 8, 12, 18, 27, 40], [5, 8, 12, 16, 20]):
        items = [(c[0], c[2], c[3]) for c in Hn.pool_crates(n, "S")]
        W = sum(w for _, w, _ in items) * 4 // 10
        measure(rec, "A", "A2", "knapsack_dp", "pooled tier-S crates", n,
                lambda o: A.knapsack_dp(items, W, o), size2=W, ops_name="cells")
        if dnf:
            measure(rec, "A", "A2", "brute_force", "pooled tier-S crates", n, None, size2=W, skip=True,
                    skip_note="smaller size already DNF")
            continue
        t = measure(rec, "A", "A2", "brute_force", "pooled tier-S crates", n,
                    lambda o: A.brute_force(items, W, o, limit=64), size2=W, ops_name="subsets")
        dnf = t is None


# ---------------- B and F ----------------

def exp_B1_F1(rec):
    for V in sizes(geometric(500, 2, 6), [250, 500, 1000, 2000, 4000]):
        roads, pen = Hn.synthetic_graph(V)
        g = B.Graph(V, roads, pen)
        E_ = len(roads)
        measure(rec, "B", "B1", "dijkstra_heap", "synthetic E=2V", V, lambda o: B.dijkstra(g, 0, o),
                size2=E_, ops_name="relaxations")
        measure(rec, "B", "B1", "bellman_ford", "synthetic E=2V", V, lambda o: B.bellman_ford(g, 0, o),
                size2=E_, ops_name="relaxations")
        measure(rec, "B", "B1", "bfs", "synthetic E=2V", V, lambda o: B.bfs(g, 0, o),
                size2=E_, ops_name="edges_examined")
        measure(rec, "F", "F1", "kruskal", "synthetic E=2V", V, lambda o: F.kruskal(g, 0, o),
                size2=E_, ops_name="edges_examined")
        measure(rec, "F", "F1", "prim_heap", "synthetic E=2V", V, lambda o: F.prim(g, 0, o),
                size2=E_, ops_name="edges_examined")


def exp_B2(rec):
    """Trap 48 of every group: how much the fewest-roads route overpays."""
    md = Hn.md()
    ids = [c for c in md.case_ids("X") if md.meta(c)["case_no"] == 48]
    for cid in ids[: (8 if QUICK else 40)]:
        c = md.load(cid, ["locations", "roads"])
        pen = [l[2] for l in c.locations]
        g = B.Graph(len(pen), c.roads, pen)
        worst = 0
        for t in ("target_0", "target_1", "target_2"):
            p = B.plan(g, 0, c.meta[t])
            if p["route"]:
                worst = max(worst, p["fewest_roads_cost"] / max(1, p["cost"]))
        measure(rec, "B", "B2", "dijkstra_heap", f"trap 48 case {cid}", len(pen),
                lambda o: B.dijkstra(g, 0, o), size2=len(c.roads), ops_name="relaxations",
                note=f"fewest-roads/cheapest = {worst:.2f}", memory=False)


# ---------------- C ----------------

def exp_C1(rec):
    for n in sizes(geometric(1000, 2, 6), [500, 1000, 2000, 4000, 8000]):
        ws = Hn.pool_windows(n)
        v = C.max_value_dp(ws)[0]
        g = C.value_greedy_eft(ws)[0]
        measure(rec, "C", "C1", "weighted_dp", "pooled windows", n, lambda o: C.max_value_dp(ws, o),
                ops_name="key_comparisons", note=f"value {v}")
        measure(rec, "C", "C1", "greedy_eft", "pooled windows", n, lambda o: C.value_greedy_eft(ws, o),
                ops_name="key_comparisons", note=f"value {g} = {100 * g / v:.1f}% of DP")


# ---------------- D ----------------

def exp_D1(rec):
    for m in sizes(geometric(2000, 2, 6), [1000, 2000, 4000, 8000, 16000]):
        al = Hn.pool_alarms(m)
        measure(rec, "D", "D1", "binary_heap", "pooled alarms", m, lambda o: D.heap_release(al, o))
        measure(rec, "D", "D1", "sorted_array", "pooled alarms", m, lambda o: D.sorted_release(al, o),
                note="ops = comparisons + shifts")
        measure(rec, "D", "D1", "bucket_queue", "pooled alarms", m, lambda o: D.bucket_release(al, o))


# ---------------- E ----------------

def exp_E1(rec):
    md = Hn.md()
    for n in sizes(geometric(20000, 2, 6), [10000, 20000, 40000, 80000, 160000]):
        text = Hn.pool_log(n, "L")
        pat = text[n // 2: n // 2 + 12]           # a phrase that does occur
        for name, fn, on in (("kmp", E.kmp_search, "char_comparisons"),
                             ("naive", E.naive_search, "char_comparisons"),
                             ("rabin_karp", E.rabin_karp, None)):
            measure(rec, "E", "E1", name, "pooled logs, m=12", n, lambda o: fn(text, pat, o),
                    ops_name=on, memory=False)
    # near-miss trap: the longest trap-49 log of the release with its own length-40 pattern.
    # Logs of different groups repeat different blocks, so they are not pooled here; the
    # sizes are prefixes of one log.
    traps = [c for c in md.case_ids("X") if md.meta(c)["case_no"] == 49]
    best = max(traps, key=lambda c: len(md.load(c, ["radio_log"]).radio_log))
    tc = md.load(best, ["radio_log", "radio_patterns"])
    pat = tc.radio_patterns[-1][1]
    for n in sizes(geometric(6000, 2, 5), [3000, 6000, 12000, 24000, 48000]):
        ttext = tc.radio_log[:n]
        for name, fn, on in (("kmp", E.kmp_search, "char_comparisons"),
                             ("naive", E.naive_search, "char_comparisons"),
                             ("rabin_karp", E.rabin_karp, None)):
            measure(rec, "E", "E1t", name, f"trap-49 log {best}, m={len(pat)}", n,
                    lambda o: fn(ttext, pat, o), ops_name=on, memory=False)


def exp_E2(rec):
    r = random.Random(Hn.SEED)
    alpha = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
    for n in sizes(geometric(100, 2, 6), [50, 100, 200, 400, 800]):
        a = "".join(r.choice(alpha) for _ in range(n))
        b = list(a)
        for _ in range(n // 10):
            b[r.randrange(n)] = r.choice(alpha)
        b = "".join(b)
        measure(rec, "E", "E2", "edit_dp_table", "random reports", n, lambda o: E.edit_distance(a, b, o),
                ops_name="cells")
        measure(rec, "E", "E2", "edit_dp_two_rows", "random reports", n,
                lambda o: E.edit_distance_2row(a, b, o), ops_name="cells")
    for n in sizes([4, 5, 6, 7, 8, 9, 10], [3, 4, 5, 6, 7]):
        a = "".join(r.choice(alpha) for _ in range(n))
        b = "".join(r.choice(alpha) for _ in range(n))
        measure(rec, "E", "E2r", "edit_recursive", "random reports", n, lambda o: E.edit_recursive(a, b, o),
                ops_name="calls", memory=False)
        measure(rec, "E", "E2r", "edit_dp_table", "random reports", n, lambda o: E.edit_distance(a, b, o),
                ops_name="cells", memory=False)


def exp_E3(rec):
    for n in sizes(geometric(25000, 2, 6), [10000, 20000, 40000, 80000, 160000]):
        for inst, text in (("pooled logs", Hn.pool_log(n, "L")), ("trap-49 logs", Hn.pool_log(n, "X", case_no=49))):
            hb = E.huffman_code(text)[1]
            fb = E.fixed_code(text)[1]
            measure(rec, "E", "E3", "huffman", inst, n, lambda o: E.huffman_code(text, o),
                    note=f"bits {hb} = {100 * hb / fb:.1f}% of fixed", memory=False)
            measure(rec, "E", "E3", "fixed_length", inst, n, lambda o: E.fixed_code(text, o),
                    note=f"bits {fb}", memory=False)


# ---------------- G ----------------

def exp_G1(rec):
    r = random.Random(Hn.SEED)
    dims = []
    for cid in Hn.consecutive_cases("L"):
        dims += Hn.md().load(cid, ["pipeline_dims"]).pipeline_dims
        if len(dims) > 700:
            break
    for n in sizes(geometric(25, 2, 5) + [600], [10, 20, 40, 80, 160]):
        d = dims[: n + 1]
        best = G.matrix_chain_dp(d)[0]
        ltr = G.left_to_right(d)[0]
        measure(rec, "G", "G1", "chain_dp", "pooled dims", n, lambda o: G.matrix_chain_dp(d, o),
                ops_name="cells", note=f"left-to-right / best = {ltr / best:.2f}")
    for n in sizes([4, 6, 8, 10, 12, 14], [4, 6, 8, 10, 11]):
        d = dims[: n + 1]
        measure(rec, "G", "G1b", "chain_brute", "pooled dims", n, lambda o: G.chain_brute(d, o),
                ops_name="calls", memory=False)
        measure(rec, "G", "G1b", "chain_dp", "pooled dims", n, lambda o: G.matrix_chain_dp(d, o),
                ops_name="cells", memory=False)


def exp_G2(rec):
    md = Hn.md()
    # longest drums of the master data, cut to the wanted length
    prices = None
    for cid in Hn.consecutive_cases("L"):
        p = md.load(cid, ["drum_prices"]).drum_prices
        if len(p) > 2000:
            prices = p
            break
    for L in sizes(geometric(125, 2, 5), [50, 100, 200, 400, 800]):
        price = prices[: L + 1]
        best = G.rod_cut_dp(price)[0]
        gv = G.rod_cut_greedy(price)[0]
        measure(rec, "G", "G2", "rod_dp", "master drum prices", L, lambda o: G.rod_cut_dp(price, o),
                ops_name="cells", note=f"greedy = {100 * gv / best:.2f}% of best")
        measure(rec, "G", "G2", "rod_greedy", "master drum prices", L, lambda o: G.rod_cut_greedy(price, o),
                ops_name="cells")


# ---------------- H ----------------

def nearest_case(field, value, pool):
    md = Hn.md()
    return min(pool, key=lambda c: (abs(md.meta(c)[field] - value), c))


def exp_H1(rec):
    md = Hn.md()
    pool = Hn.consecutive_cases()
    dnf = False
    for target in sizes([7, 10, 14, 20, 28, 40], [7, 10, 14, 20]):
        cid = nearest_case("safety_vars", target, pool)
        c = md.load(cid, ["safety_rules"])
        n = c.meta["safety_vars"]
        rules = c.safety_rules
        measure(rec, "H", "H1", "dpll", f"case {cid}", n, lambda o: H.dpll(n, rules, o),
                size2=len(rules), ops_name="search_nodes", memory=False)
        if n > 30 or dnf:
            measure(rec, "H", "H1", "sat_brute", f"case {cid}", n, None, size2=len(rules), skip=True,
                    skip_note=f"2^{n} assignments, refused (predicted far past 5 min)")
            continue
        t = measure(rec, "H", "H1", "sat_brute", f"case {cid}", n, lambda o: H.sat_brute(n, rules, o, limit=40),
                    size2=len(rules), ops_name="assignments", memory=False)
        dnf = t is None


def exp_H2(rec):
    md = Hn.md()
    vals = []
    for cid in Hn.consecutive_cases("L"):
        vals += [v for _, v, _ in md.load(cid, ["rations"]).rations]
        if len(vals) > 1000:
            break
    r = random.Random(Hn.SEED)
    for n in sizes([6, 9, 13, 19, 27, 64, 128], [6, 9, 13, 19]):
        items = list(enumerate(vals[:n]))
        picked = sorted(r.sample(range(n), max(1, n // 3)))
        for inst, T in (("planted target", sum(vals[i] for i in picked)),
                        ("no solution, T = total + 1", sum(vals[:n]) + 1)):
            measure(rec, "H", "H2", "subset_dp", inst, n, lambda o: H.subset_sum_dp(items, T, o),
                    size2=T, ops_name="cells", memory=False)
            measure(rec, "H", "H2", "subset_brute", inst, n,
                    lambda o: H.subset_brute(items, T, o, limit=40), size2=T, ops_name="subsets",
                    memory=False, skip=n > 27, skip_note=f"2^{n} subsets, refused (predicted far past 5 min)")


def exp_H3(rec):
    pts_all = [(x, y) for _, x, y in Hn.pool_sites(4000)]
    for n in sizes([5, 6, 7, 8, 9, 10, 11], [5, 6, 7, 8]):
        pts = pts_all[:n]
        measure(rec, "H", "H3b", "tsp_brute", "pooled sites", n, lambda o: H.tsp_brute(pts, o, limit=12),
                ops_name="orders", memory=False)
    for n in sizes([6, 8, 10, 12, 14, 16], [5, 6, 8, 10, 12]):
        pts = pts_all[:n]
        measure(rec, "H", "H3", "held_karp", "pooled sites", n, lambda o: H.held_karp(pts, o), ops_name="states")
    for n in sizes(geometric(200, 2, 5), [100, 200, 400, 800]):
        pts = pts_all[:n]
        nnL, nno = H.nearest_neighbour(pts)
        measure(rec, "H", "H3h", "nearest_neighbour", "pooled sites", n, lambda o: H.nearest_neighbour(pts, o),
                ops_name="distance_checks", note=f"length {nnL}", memory=False)
        optL = H.two_opt(pts, nno)[0]
        measure(rec, "H", "H3h", "nn_plus_2opt", "pooled sites", n,
                lambda o: H.two_opt(pts, H.nearest_neighbour(pts)[1], o), ops_name="distance_checks",
                note=f"length {optL} = {100 * optL / nnL:.1f}% of NN", memory=False)


def exp_H4(rec):
    md = Hn.md()
    pool = Hn.consecutive_cases()
    seen = set()
    for target in sizes([6, 9, 13, 19, 28, 40, 100, 300], [6, 9, 13, 19]):
        cid = nearest_case("sensor_nodes", target, pool)
        if cid in seen:
            continue
        seen.add(cid)
        c = md.load(cid, ["sensor_edges"])
        n, k = c.meta["sensor_nodes"], c.meta["sensor_k"]
        e = c.sensor_edges
        measure(rec, "H", "H4", "vc_fpt", f"case {cid} k={k}", n, lambda o: H.vc_fpt(n, e, k, o),
                size2=len(e), ops_name="search_nodes", memory=False)
        measure(rec, "H", "H4", "vc_fpt_exact_min", f"case {cid}", n,
                lambda o: H.vc_minimum(n, e, o), size2=len(e), ops_name="search_nodes", memory=False,
                skip=n > 60, skip_note="exact minimum not attempted above 60 nodes")
        measure(rec, "H", "H4", "vc_brute", f"case {cid}", n, lambda o: H.vc_brute(n, e, o, limit=64),
                size2=len(e), ops_name="subsets", memory=False, skip=n > 30,
                skip_note="subsets by size, refused above 30 nodes")


# ---------------- I ----------------

def exp_I1(rec):
    for n in sizes(geometric(500, 2, 6), [250, 500, 1000, 2000, 4000]):
        pts = Hn.pool_sites(n)
        measure(rec, "I", "I1", "closest_dc", "pooled sites", n, lambda o: I.closest_pair_dc(pts, o),
                ops_name="distance_checks")
        measure(rec, "I", "I1", "closest_brute", "pooled sites", n, lambda o: I.closest_pair_brute(pts, o),
                ops_name="distance_checks", memory=False)


def exp_I2(rec):
    crates = Hn.pool_crates(20000, "L")
    for d in sizes(geometric(500, 2, 6), [250, 500, 1000, 2000, 4000]):
        k = d // 8
        sa = "".join(str(c[5]) for c in crates[:k])
        sb = "".join(str(c[5]) for c in crates[k:2 * k])
        a, b = I.to_limbs(sa), I.to_limbs(sb)
        measure(rec, "I", "I2", "karatsuba", "pooled serials", len(sa), lambda o: I.karatsuba(a, b, o),
                ops_name="limb_mults")
        measure(rec, "I", "I2", "schoolbook", "pooled serials", len(sa), lambda o: I.schoolbook(a, b, o),
                ops_name="limb_mults")


# ---------------- sorting on the dock-order trap ----------------

def exp_S1(rec):
    md = Hn.md()
    ids = [c for c in Hn.consecutive_cases("X") if md.meta(c)["case_no"] == 46]
    crates = md.load(ids[0], ["crates"]).crates
    # pick the first field the trap made monotone in crate_id order
    fields = {"value": 3, "weight": 2, "expiry": 4, "serial": 5}
    mono = None
    for name, i in fields.items():
        col = [c[i] for c in crates]
        if col == sorted(col) or col == sorted(col, reverse=True):
            mono = (name, i)
            break
    name, i = mono
    # sizes are prefixes of the one trap case, so never ask for more crates than it has
    wanted = sizes(geometric(125, 2, 6), [125, 250, 500, 1000])
    for n in sorted({min(n, len(crates)) for n in wanted}):
        sub = crates[:n]
        measure(rec, "S", "S1", "merge_sort", f"case {ids[0]} by {name}", n,
                lambda o: merge_sort(sub, key=lambda c: (c[i], c[0]), ops=o), ops_name="key_comparisons")
        measure(rec, "S", "S1", "quicksort_first_pivot", f"case {ids[0]} by {name}", n,
                lambda o: quicksort_first_pivot(sub, key=lambda c: (c[i], c[0]), ops=o),
                ops_name="key_comparisons")


EXPERIMENTS = {
    "S1": exp_S1, "A1": exp_A1, "B1": exp_B1_F1, "B2": exp_B2, "C1": exp_C1, "D1": exp_D1,
    "E1": exp_E1, "E2": exp_E2, "E3": exp_E3, "G1": exp_G1, "G2": exp_G2, "H1": exp_H1,
    "H2": exp_H2, "H3": exp_H3, "H4": exp_H4, "I1": exp_I1, "I2": exp_I2, "A2": exp_A2,
}


def hardware_note(path):
    lines = [f"python {platform.python_version()} ({platform.python_implementation()})",
             f"platform {platform.platform()}"]
    try:
        cpu = subprocess.run(["lscpu"], capture_output=True, text=True).stdout
        lines += [l.strip() for l in cpu.splitlines() if l.startswith(("Model name", "CPU(s)", "Thread"))]
        mem = subprocess.run(["free", "-g"], capture_output=True, text=True).stdout.splitlines()[1]
        lines.append("memory " + " ".join(mem.split()[:2]) + " GB")
    except Exception:
        pass
    lines.append("timing: time.perf_counter, single thread, one warm-up then median of 5, data loading excluded")
    lines.append("memory: tracemalloc peak during one extra run, input built before tracing")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv=None):
    global QUICK
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--out", default=os.path.join(Hn.ROOT, "results", "results.csv"))
    a = ap.parse_args(argv)
    QUICK = a.quick
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    hardware_note(os.path.join(os.path.dirname(a.out), "hardware.txt"))
    rec = Hn.Recorder(a.out)
    for key, fn in EXPERIMENTS.items():
        if a.only and key not in a.only:
            continue
        print(f"== {key}", flush=True)
        fn(rec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
