"""Fit growth curves and draw the plots from results/results.csv.

  python experiments/analyze.py

Writes results/fits.csv, results/comparison_tables.md and results/plots/*.png.
Polynomial claims use a log-log fit (slope = exponent). Exponential claims use
a semi-log fit of log2(time) against n, reported as the base b in time ~ b^n.
Points faster than MIN_T are left out of a fit (timer noise) unless that
would leave fewer than five points.
"""
import csv
import math
import os
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "results")
PLOTS = os.path.join(RES, "plots")
MIN_T = 5e-5

EXPONENTIAL = {("A2", "brute_force"), ("E2r", "edit_recursive"), ("G1b", "chain_brute"),
               ("H1", "sat_brute"), ("H1", "dpll"), ("H2", "subset_brute"), ("H3", "held_karp"),
               ("H3b", "tsp_brute"), ("H4", "vc_brute"), ("H4", "vc_fpt"), ("H4", "vc_fpt_exact_min")}

T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306,
        9: 2.262, 10: 2.228, 12: 2.179, 15: 2.131, 20: 2.086, 30: 2.042}


def tval(df):
    if df in T975:
        return T975[df]
    keys = sorted(k for k in T975 if k <= df)
    return T975[keys[-1]] if keys else 12.706


def linfit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b = sxy / sxx
    a = my - b * mx
    res = [y - (a + b * x) for x, y in zip(xs, ys)]
    sse = sum(r * r for r in res)
    sst = sum((y - my) ** 2 for y in ys)
    r2 = 1 - sse / sst if sst > 0 else 1.0
    se = math.sqrt(sse / (n - 2) / sxx) if n > 2 else float("nan")
    return a, b, se, r2


def load():
    rows = []
    with open(os.path.join(RES, "results.csv")) as fh:
        for r in csv.DictReader(fh):
            rows.append(r)
    return rows


def series(rows):
    s = defaultdict(list)
    for r in rows:
        s[(r["experiment"], r["algorithm"], r["instance"])].append(r)
    return s


def group_instances(key):
    """B2/H1/H4 use one case per size: treat all of them as one series."""
    exp, alg, inst = key
    if exp in ("B2", "H1", "H4"):
        return (exp, alg, "master cases")
    return key


def fit_series(pts, exponential):
    """pts: list of (size, value). Returns dict or None."""
    use = [(s, v) for s, v in pts if v > MIN_T]
    if len(use) < 5:
        use = [(s, v) for s, v in pts if v > 0]
    if len(use) < 3:
        return None
    if exponential:
        xs = [s for s, _ in use]
        ys = [math.log2(v) for _, v in use]
    else:
        xs = [math.log2(s) for s, _ in use]
        ys = [math.log2(v) for _, v in use]
    a, b, se, r2 = linfit(xs, ys)
    ci = tval(len(use) - 2) * se if len(use) > 2 else float("nan")
    rel = [abs(2 ** (a + b * x) - 2 ** y) / 2 ** y for x, y in zip(xs, ys)]
    out = {"n_points": len(use), "intercept": a, "slope": b, "ci95": ci, "r2": r2,
           "mean_rel_err": sum(rel) / len(rel), "max_rel_err": max(rel)}
    if exponential:
        out["base"] = 2 ** b
        out["base_lo"] = 2 ** (b - ci)
        out["base_hi"] = 2 ** (b + ci)
    return out


def predict(f, size, exponential):
    x = size if exponential else math.log2(size)
    return 2 ** (f["intercept"] + f["slope"] * x)


def analyze(rows):
    fits = []
    grouped = defaultdict(list)
    for r in rows:
        grouped[group_instances((r["experiment"], r["algorithm"], r["instance"]))].append(r)
    for key, rs in sorted(grouped.items()):
        exp, alg, inst = key
        expo = (exp, alg) in EXPONENTIAL
        ok = [r for r in rs if r["status"] == "OK"]
        tp = [(int(r["size"]), float(r["time_s"])) for r in ok]
        op = [(int(r["size"]), float(r["ops"])) for r in ok if r["ops"] not in ("", "0")]
        ft = fit_series(tp, expo)
        fo = fit_series(op, expo) if len(op) >= 3 else None
        dnf = [r for r in rs if r["status"] == "DNF"]
        preds = []
        if ft:
            for r in dnf:
                preds.append((int(r["size"]), predict(ft, int(r["size"]), expo)))
        fits.append({"experiment": exp, "algorithm": alg, "instance": inst, "model": "semi-log" if expo else "log-log",
                     "sizes": len(ok), "time_fit": ft, "ops_fit": fo, "dnf": preds})
    return fits


def write_fits(fits):
    path = os.path.join(RES, "fits.csv")
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["experiment", "algorithm", "instance", "model", "sizes_ok", "points_in_fit",
                    "time_slope", "time_slope_ci95", "time_base", "time_base_lo", "time_base_hi", "r2",
                    "mean_rel_err", "max_rel_err", "ops_slope", "ops_slope_ci95", "ops_r2", "dnf_predictions_s"])
        for f in fits:
            t, o = f["time_fit"], f["ops_fit"]
            w.writerow([f["experiment"], f["algorithm"], f["instance"], f["model"], f["sizes"],
                        t["n_points"] if t else "",
                        f"{t['slope']:.3f}" if t else "", f"{t['ci95']:.3f}" if t else "",
                        f"{t['base']:.3f}" if t and "base" in t else "",
                        f"{t['base_lo']:.3f}" if t and "base" in t else "",
                        f"{t['base_hi']:.3f}" if t and "base" in t else "",
                        f"{t['r2']:.4f}" if t else "", f"{t['mean_rel_err']:.3f}" if t else "",
                        f"{t['max_rel_err']:.3f}" if t else "",
                        f"{o['slope']:.3f}" if o else "", f"{o['ci95']:.3f}" if o else "",
                        f"{o['r2']:.4f}" if o else "",
                        "; ".join(f"n={s}: {p:.3g}" for s, p in f["dnf"])])
    return path


# ---------------- plots ----------------

STYLES = [("o", "-"), ("s", "--"), ("^", ":"), ("D", "-."), ("v", (0, (5, 2, 1, 2))), ("x", (0, (1, 1)))]
GREYS = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b"]   # line colours; all text stays black


def setup():
    plt.rcParams.update({
        "font.size": 20, "axes.titlesize": 22, "axes.labelsize": 22, "legend.fontsize": 18,
        "xtick.labelsize": 18, "ytick.labelsize": 18, "lines.linewidth": 2.5, "lines.markersize": 11,
        "text.color": "black", "axes.labelcolor": "black", "xtick.color": "black", "ytick.color": "black",
        "axes.edgecolor": "black", "figure.facecolor": "white", "axes.facecolor": "white",
        "savefig.facecolor": "white", "legend.edgecolor": "black", "legend.framealpha": 1.0,
    })


def plot(rows, exp_ids, fname, title, xlabel, ylabel="time (seconds)", value="time_s", logx=True, logy=True,
         label_fn=None, keep=None):
    fig, ax = plt.subplots(figsize=(12, 6.3))
    groups = defaultdict(list)
    for r in rows:
        if r["experiment"] in exp_ids and r["status"] == "OK" and r[value] not in ("", "0"):
            if keep and not keep(r):
                continue
            groups[(r["experiment"], r["algorithm"], r["instance"] if r["experiment"] not in ("B2", "H1", "H4") else "")].append(r)
    for i, (k, rs) in enumerate(sorted(groups.items())):
        rs.sort(key=lambda r: int(r["size"]))
        xs = [int(r["size"]) for r in rs]
        ys = [float(r[value]) for r in rs]
        m, ls = STYLES[i % len(STYLES)]
        lab = label_fn(k) if label_fn else k[1]
        ax.plot(xs, ys, marker=m, linestyle=ls, color=GREYS[i % len(GREYS)], label=lab,
                markerfacecolor="white" if i % 2 else GREYS[i % len(GREYS)], markeredgewidth=2)
    if logx:
        ax.set_xscale("log", base=2)
    if logy:
        ax.set_yscale("log")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, which="major", color="#cccccc", linewidth=0.8)
    ax.legend(loc="best")
    fig.tight_layout()
    path = os.path.join(PLOTS, fname)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def draw_all(rows):
    os.makedirs(PLOTS, exist_ok=True)
    setup()
    L = []
    L.append(plot(rows, {"A1"}, "A1_knapsack_time.png", "Module A: 0/1 DP vs ratio greedy",
                  "number of crates n (W = 30% of total weight)"))
    L.append(plot(rows, {"A2"}, "A2_knapsack_bruteforce.png", "Module A: brute force vs DP on small n",
                  "number of crates n", logx=False))
    L.append(plot(rows, {"B1"}, "B1_routes_time.png", "Module B: shortest routes, E = 2V",
                  "number of locations V"))
    L.append(plot(rows, {"B1"}, "B1_routes_ops.png", "Module B: operations counted",
                  "number of locations V", ylabel="relaxations / edges examined", value="ops"))
    L.append(plot(rows, {"F1"}, "F1_cable_time.png", "Module F: Kruskal vs Prim, E = 2V",
                  "number of locations V"))
    L.append(plot(rows, {"C1"}, "C1_windows_time.png", "Module C: weighted DP vs earliest-finish greedy",
                  "number of windows n"))
    L.append(plot(rows, {"D1"}, "D1_queue_time.png", "Module D: alarm queue, wall time",
                  "number of alarms m"))
    L.append(plot(rows, {"D1"}, "D1_queue_ops.png", "Module D: alarm queue, counted operations",
                  "number of alarms m", ylabel="comparisons + moves or shifts", value="ops"))
    L.append(plot(rows, {"E1"}, "E1_search_normal.png", "Module E: phrase search, normal logs (m = 12)",
                  "log length n (symbols)"))
    L.append(plot(rows, {"E1t"}, "E1t_search_trap.png", "Module E: phrase search, near-miss trap log (m = 40)",
                  "log length n (symbols)"))
    L.append(plot(rows, {"E1t", "E1"}, "E1_search_ops.png", "Module E: character comparisons",
                  "log length n (symbols)", ylabel="character comparisons", value="ops",
                  keep=lambda r: r["algorithm"] != "rabin_karp",
                  label_fn=lambda k: f"{k[1]} ({'trap log' if k[0] == 'E1t' else 'normal log'})"))
    L.append(plot(rows, {"E2"}, "E2_edit_dp.png", "Module E: edit distance DP", "report length p = q"))
    L.append(plot(rows, {"E2r"}, "E2r_edit_recursive.png", "Module E: plain recursion vs DP",
                  "report length p = q", logx=False))
    L.append(plot(rows, {"E3"}, "E3_huffman.png", "Module E: Huffman vs fixed-length code",
                  "log length n (symbols)", label_fn=lambda k: f"{k[1]} ({k[2]})"))
    L.append(plot(rows, {"G1"}, "G1_chain.png", "Module G: matrix-chain DP", "number of matrices n"))
    L.append(plot(rows, {"G1b"}, "G1b_chain_brute.png", "Module G: every bracketing vs DP",
                  "number of matrices n", logx=False))
    L.append(plot(rows, {"G2"}, "G2_drum.png", "Module G: drum cutting", "drum length L"))
    L.append(plot(rows, {"H1"}, "H1_sat.png", "Module H: safety rules (3-SAT)", "number of switches n", logx=False))
    L.append(plot(rows, {"H2"}, "H2_subset.png", "Module H: rations (subset sum)", "number of ration items n",
                  logx=False, label_fn=lambda k: f"{k[1]} ({k[2]})"))
    L.append(plot(rows, {"H3", "H3b"}, "H3_tour_exact.png", "Module H: exact tours", "number of sites n", logx=False))
    L.append(plot(rows, {"H3h"}, "H3h_tour_heuristic.png", "Module H: tour heuristics", "number of sites n"))
    L.append(plot(rows, {"H4"}, "H4_cover.png", "Module H: sensor cover", "number of sensor nodes n", logx=False))
    L.append(plot(rows, {"I1"}, "I1_closest.png", "Module I: closest pair", "number of sites n"))
    L.append(plot(rows, {"I2"}, "I2_multiply.png", "Module I: long multiplication", "digits per number d"))
    L.append(plot(rows, {"S1"}, "S1_dock_order.png", "Dock-order trap: sorting already-sorted crates",
                  "number of crates n"))
    L.append(quality_plot(rows))
    return L


def quality_plot(rows):
    """Baseline value as a percentage of the exact optimum (A1, C1, G2)."""
    fig, ax = plt.subplots(figsize=(12, 6.3))
    i = 0
    for exp, alg, label in (("A1", "greedy_ratio", "A: ratio greedy / DP"),
                            ("C1", "greedy_eft", "C: earliest-finish greedy / DP"),
                            ("G2", "rod_dp", "G: density greedy / DP")):
        rs = sorted((r for r in rows if r["experiment"] == exp and r["algorithm"] == alg and r["status"] == "OK"),
                    key=lambda r: int(r["size"]))
        xs, ys = [], []
        for r in rs:
            note = r["note"]
            try:
                pct = float(note.split("%")[0].split()[-1])
            except (ValueError, IndexError):
                continue
            xs.append(int(r["size"]))
            ys.append(pct)
        if xs:
            m, ls = STYLES[i]
            ax.plot(xs, ys, marker=m, linestyle=ls, color=GREYS[i], label=label,
                    markerfacecolor="white" if i % 2 else GREYS[i], markeredgewidth=2)
            i += 1
    ax.set_xscale("log", base=2)
    ax.set_xlabel("input size (crates, windows or drum length)")
    ax.set_ylabel("baseline value, % of optimum")
    ax.set_title("How far the fast baselines fall short")
    ax.grid(True, color="#cccccc", linewidth=0.8)
    ax.legend(loc="best")
    fig.tight_layout()
    path = os.path.join(PLOTS, "quality_baselines.png")
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def comparison_tables(rows, fits):
    """Markdown tables: primary vs baseline at the largest size both finished."""
    out = ["# Comparison tables", "",
           "Primary algorithm against its baseline on identical inputs, at the largest size where both finished.", "",
           "| Exp | Primary | Baseline | Size | Primary time (s) | Baseline time (s) | Speed-up | Primary ops | Baseline ops |",
           "|---|---|---|---|---|---|---|---|---|"]
    pairs = [("A1", "knapsack_dp", "greedy_ratio"), ("A2", "knapsack_dp", "brute_force"),
             ("B1", "dijkstra_heap", "bellman_ford"), ("F1", "kruskal", "prim_heap"),
             ("C1", "weighted_dp", "greedy_eft"), ("D1", "binary_heap", "sorted_array"),
             ("D1", "binary_heap", "bucket_queue"), ("E1", "kmp", "naive"), ("E1t", "kmp", "naive"),
             ("E1t", "kmp", "rabin_karp"), ("E2r", "edit_dp_table", "edit_recursive"),
             ("E3", "huffman", "fixed_length"), ("G1b", "chain_dp", "chain_brute"), ("G2", "rod_dp", "rod_greedy"),
             ("H1", "dpll", "sat_brute"), ("H2", "subset_dp", "subset_brute"), ("H3", "held_karp", None),
             ("I1", "closest_dc", "closest_brute"), ("I2", "karatsuba", "schoolbook"),
             ("S1", "merge_sort", "quicksort_first_pivot")]
    for exp, p, b in pairs:
        if b is None:
            continue
        P = {(r["size"], r["instance"]): r for r in rows if r["experiment"] == exp and r["algorithm"] == p and r["status"] == "OK"}
        Bm = {(r["size"], r["instance"]): r for r in rows if r["experiment"] == exp and r["algorithm"] == b and r["status"] == "OK"}
        common = [k for k in P if k in Bm]
        if not common:
            continue
        k = max(common, key=lambda k: int(k[0]))
        tp, tb = float(P[k]["time_s"]), float(Bm[k]["time_s"])
        out.append(f"| {exp} | {p} | {b} | {k[0]} | {tp:.4g} | {tb:.4g} | {tb / tp:.2f}x | {P[k]['ops']} | {Bm[k]['ops']} |")
    out += ["", "## Growth fits", "",
            "log-log rows give the exponent k in time ~ n^k; semi-log rows give the base b in time ~ b^n.", "",
            "| Exp | Algorithm | Instance | Model | Points | Slope (95% CI) | Base (95% CI) | R^2 | Mean rel. error | Ops slope |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for f in fits:
        t, o = f["time_fit"], f["ops_fit"]
        if not t:
            continue
        base = f"{t['base']:.2f} ({t['base_lo']:.2f} to {t['base_hi']:.2f})" if "base" in t else ""
        ops_slope = f"{o['slope']:.2f}" if o else ""
        out.append(f"| {f['experiment']} | {f['algorithm']} | {f['instance']} | {f['model']} | {t['n_points']} | "
                   f"{t['slope']:.2f} +/- {t['ci95']:.2f} | {base} | {t['r2']:.3f} | "
                   f"{t['mean_rel_err']:.2f} | {ops_slope} |")
    dn = [f for f in fits if f["dnf"]]
    if dn:
        out += ["", "## DNF and refused runs, with predicted time", "", "| Exp | Algorithm | Size | Predicted time (s) |",
                "|---|---|---|---|"]
        for f in dn:
            for s, p in f["dnf"]:
                out.append(f"| {f['experiment']} | {f['algorithm']} | {s} | {p:.3g} |")
    path = os.path.join(RES, "comparison_tables.md")
    with open(path, "w") as fh:
        fh.write("\n".join(out) + "\n")
    return path


def main():
    rows = load()
    fits = analyze(rows)
    print(write_fits(fits))
    print(comparison_tables(rows, fits))
    for p in draw_all(rows):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
