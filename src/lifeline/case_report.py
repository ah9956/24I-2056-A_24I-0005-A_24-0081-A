"""Run every decision module once on one case and describe the outcome.

Used by `python run.py case <case_id>`. Modules A to I each get the case's
own data; results are checked by their invariant and, on tier S, against
the authors' claims.
"""
import sys

from .modules import inventory as A, routes as B, scheduling as C, equeue as D
from .modules import radio as E, cable as F, chains as G, hard as H, nearest as I
from .validation import validate

sys.set_int_max_str_digits(0) if hasattr(sys, "set_int_max_str_digits") else None


def case_report(case):
    m = case.meta
    lines = [f"Case {case.case_id}: tier {case.tier}, case study {case.scenario}"]
    issues = validate(case)
    lines.append(f"validation: {len(issues)} issue(s)" + "".join("\n  " + str(i) for i in issues))
    fatal = {i.module for i in issues if i.fatal}
    cl = case.claims or {}

    def claim(key, got):
        if key in cl:
            return f" (claim {cl[key]}: {'match' if cl[key] == got else 'MISMATCH'})"
        return ""

    if "A" not in fatal:
        cr = [(c[0], c[2], c[3]) for c in case.crates]
        W = m["capacity"]
        v, w, ch = A.knapsack_dp(cr, W)
        gv = A.greedy_ratio(cr, W)[0]
        lines.append(f"A  truck: {len(cr)} crates, capacity {W}. DP value {v} ({w} kg, {len(ch)} crates){claim('cargo_opt', v)};"
                     f" ratio greedy {gv} ({100 * gv / v if v else 100:.1f}% of optimum)")
    if "B" not in fatal:
        pen = [l[2] for l in case.locations]
        g = B.Graph(len(pen), case.roads, pen)
        for t in ("target_0", "target_1", "target_2"):
            p = B.plan(g, 0, m[t])
            if p["route"] is None:
                lines.append(f"B  route to {t}={m[t]}: unreachable")
            else:
                lines.append(f"B  route to {t}={m[t]}: cheapest cost {p['cost']} over {len(p['route']) - 1} roads;"
                             f" fewest roads {len(p['fewest_roads_route']) - 1} costing {p['fewest_roads_cost']}")
        tot, roads = F.kruskal(g, 0)
        lines.append(f"F  cable: Kruskal {tot} over {len(roads)} roads, Prim {F.prim(g, 0)[0]}")
    if "C" not in fatal:
        n, _ = C.max_count_greedy(case.windows)
        v, ch = C.max_value_dp(case.windows)
        gv = C.value_greedy_eft(case.windows)[0]
        lines.append(f"C  windows: {len(case.windows)}. Most windows {n}{claim('window_count_opt', n)};"
                     f" best value {v}{claim('window_value_opt', v)}; greedy-EFT value {gv}")
    if "D" not in fatal:
        rel = D.heap_release(case.incidents)
        st = D.wait_stats(case.incidents, rel)
        lines.append(f"D  alarms: {st['alarms']} released by tick {st['last_tick']}, mean wait {st['mean_wait']:.2f},"
                     f" first five {[a for a, _ in rel[:5]]}")
    if "E" not in fatal:
        ok = all(len(E.kmp_search(case.radio_log, p)) == cnt for _, p, cnt in case.radio_patterns)
        lines.append(f"E  log of {len(case.radio_log)} symbols; KMP counts of the six patterns "
                     f"{[len(E.kmp_search(case.radio_log, p)) for _, p, _ in case.radio_patterns]}"
                     f" ({'all match' if ok else 'MISMATCH'} the published counts)")
        for a, b in case.radio_reports[:1]:
            d, s = E.edit_distance(a, b)
            lines.append(f"E  reports: edit distance {d} (bound {m['edit_bound']}), script rebuilds report_b: {E.apply_script(a, s) == b}")
        code, bits = E.huffman_code(case.radio_log)
        fb = E.fixed_code(case.radio_log)[1]
        lines.append(f"E  Huffman: {bits} bits vs fixed-length {fb} bits ({100 * bits / fb:.1f}%)")
    if "G" not in fatal:
        c, br = G.matrix_chain_dp(case.pipeline_dims)
        lr = G.left_to_right(case.pipeline_dims)[0]
        lines.append(f"G  chain of {len(case.pipeline_dims) - 1} stages: best {c} multiplications, left-to-right {lr}")
        v, pieces = G.rod_cut_dp(case.drum_prices)
        gv = G.rod_cut_greedy(case.drum_prices)[0]
        lines.append(f"G  drum length {len(case.drum_prices) - 1}: best price {v}{claim('drum_opt', v)} with {len(pieces)} pieces;"
                     f" density greedy {gv}")
    if "H" not in fatal:
        try:
            s = H.dpll(m["safety_vars"], case.safety_rules)
            lines.append(f"H  safety: {len(case.safety_rules)} rules over {m['safety_vars']} switches: "
                         + ("no assignment" if s is None else f"satisfied, verified {H.check_assignment(case.safety_rules, s)[0]}"))
        except H.BudgetExceeded:
            lines.append("H  safety: search budget exceeded, no answer")
        r = H.subset_sum_dp([(i, v) for i, v, p in case.rations], m["rations_target"])
        lines.append(f"H  rations: target {m['rations_target']}: " + ("no selection" if r is None else f"{len(r)} items reach it"))
        pts = [(x, y) for _, x, y in case.sites]
        L, o, exact = H.solve_tour(pts)
        lines.append(f"H  tour of {len(pts)} sites: {L}{' (exact)' if exact else ' (NN + 2-opt)'}{claim('tour_opt', L)};"
                     f" planted tour {m['tour_length']}")
        try:
            vc = H.vc_fpt(m["sensor_nodes"], case.sensor_edges, m["sensor_k"])
            lines.append(f"H  sensors: k = {m['sensor_k']}: " + ("none" if vc is None else f"cover of {len(vc)} nodes"))
        except H.BudgetExceeded:
            lines.append("H  sensors: search budget exceeded, no answer")
        if case.tier == "S":
            mc = H.vc_minimum(m["sensor_nodes"], case.sensor_edges)
            lines.append(f"H  smallest sensor cover {len(mc)}{claim('cover_min', len(mc))}")
    if "I" not in fatal:
        d2, a, b = I.closest_pair_dc(case.sites)
        lines.append(f"I  closest sites {a} and {b}, squared distance {d2}")
        sa, sb = I.serial_numbers(case.crates)
        prod = I.multiply_strings(sa, sb)
        lines.append(f"I  serial product: {len(sa)} x {len(sb)} digits -> {len(prod)} digits, ends ...{prod[-12:]}")
    return "\n".join(lines)
