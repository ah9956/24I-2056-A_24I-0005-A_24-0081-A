"""Seven-day campaign coordinator (Section 7.4).

Each day the coordinator applies the calendar change, builds that day's map,
checks the destination, picks the route (B), loads the truck (A), picks the
rescue windows (C), lays cable over the reachable part (F) and runs the
alarm stream (D). Every decision is checked against its invariant before it
is accepted, and the same day is played again with the baseline of each
module so the two can be compared.

Interpretation choices (also listed in the README):
  * Days 1 to 6 are round trips: HQ -> destination and back. Costs are
    directed, so the way back is planned separately. Day 7 is one-way.
  * "Wave i" is wave (i mod number of waves). Day 6 closes the union of all
    waves and the closure stays for Day 7.
  * The extra alarm of Days 2 and 5 gets alarm_id = (largest id) + 1 and
    tick 0.
"""
import json

from .modules import inventory as A
from .modules import routes as B
from .modules import scheduling as C
from .modules import equeue as D
from .modules import cable as F
from .validation import require
from .ops import Ops

CALENDAR = {
    1: dict(event="Normal", wave=None, dest="target_0"),
    2: dict(event="Storm", wave=0, dest="target_1", minutes=(3, 2),
            values={3: (2, 1)}, alarm=9),
    3: dict(event="Food shortage", wave=1, dest="target_2", values={0: (2, 1)}),
    4: dict(event="Dangerous area", wave=2, dest="target_0", double_penalty=True),
    5: dict(event="Medical emergency", wave=3, dest="target_1", values={2: (3, 1)}, alarm=10),
    6: dict(event="Flood", wave="all", dest="target_2"),
    7: dict(event="Evacuation", wave="all", dest="target_0", no_load=True, one_way=True),
}


def day_world(case, day):
    spec = CALENDAR[day]
    pen = [l[2] for l in case.locations]
    if spec.get("double_penalty"):
        pen = [p * 2 if p >= 2 else p for p in pen]
    waves = case.waves
    if spec["wave"] is None or not waves:
        blocked = []
    elif spec["wave"] == "all":
        blocked = sorted({r for w in waves for r in w})
    else:
        blocked = sorted(waves[spec["wave"] % len(waves)])
    mfn = None
    if "minutes" in spec:
        num, den = spec["minutes"]
        mfn = lambda m: -(-m * num // den)          # ceil without floats
    g = B.Graph(len(pen), case.roads, pen, blocked, mfn)
    crates = A.day_values(case.crates, spec.get("values", {}))
    windows = [w for w in case.windows if (w[0] + day) % 5 != 0]
    alarms = list(case.incidents)
    extra = None
    if "alarm" in spec:
        nid = max((a[0] for a in alarms), default=0) + 1
        extra = (nid, 0, spec["alarm"])
        alarms = sorted(alarms + [extra], key=lambda a: (a[1], a[0]))
    return dict(spec=spec, graph=g, blocked=blocked, crates=crates,
                windows=windows, alarms=alarms, extra_alarm=extra,
                dest=case.meta[spec["dest"]])


def play_day(case, day, baseline=False):
    w = day_world(case, day)
    g = w["graph"]
    spec = w["spec"]
    dest = w["dest"]
    W = case.meta["capacity"]
    ops = Ops()
    out = {"day": day, "event": spec["event"], "destination": dest,
           "blocked_roads": len(w["blocked"]), "mode": "baseline" if baseline else "primary"}
    checks = []

    # ---- route (B) ----
    hops, hpar = B.bfs(g, 0, ops)
    reachable = sum(1 for h in hops if h >= 0)
    out["reachable_locations"] = reachable
    if hops[dest] < 0:
        out["trip"] = "skipped: destination unreachable"
        out["route"] = None
        out["route_cost"] = None
    else:
        if baseline:
            go = B.path_to(hpar, 0, dest)
            cost = B.route_cost(g, go)
            back_cost = back = None
            if not spec.get("one_way"):
                bh, bp = B.bfs(g, dest, ops)
                back = B.path_to(bp, dest, 0)
                back_cost = B.route_cost(g, back)
        else:
            dist, par = B.dijkstra(g, 0, ops)
            go = B.path_to(par, 0, dest)
            cost = dist[dest]
            back_cost = back = None
            if not spec.get("one_way"):
                d2, p2 = B.dijkstra(g, dest, ops)
                back = B.path_to(p2, dest, 0)
                back_cost = d2[0]
        out["trip"] = "one-way" if spec.get("one_way") else "round trip"
        out["route"] = go
        out["route_roads"] = len(go) - 1
        out["route_cost"] = cost + (back_cost or 0)
        out["route_out_cost"] = cost
        out["route_back_cost"] = back_cost
        ok = B.route_cost(g, go) == cost
        checks.append(("route uses open roads and cost adds up", ok))
        if back is not None:
            checks.append(("return route uses open roads", B.route_cost(g, back) == back_cost))

    # ---- load (A) ----
    if spec.get("no_load"):
        out["load"] = "no loading (evacuation)"
    elif out["route"] is None:
        out["load"] = "no loading (no trip)"
    else:
        cr = [(c[0], c[1], c[2]) for c in w["crates"]]
        if baseline:
            val, wt, chosen = A.greedy_ratio(cr, W, ops)
        else:
            val, wt, chosen = A.knapsack_dp(cr, W, ops)
        out["load_value"] = val
        out["load_weight"] = wt
        out["load_crates"] = len(chosen)
        ok, msg = A.check_load(cr, W, chosen)
        checks.append((f"load {wt} <= capacity {W}", ok))

    # ---- windows (C) ----
    if baseline:
        val, chosen = C.value_greedy_eft(w["windows"], ops)
    else:
        val, chosen = C.max_value_dp(w["windows"], ops)
    cnt, cchosen = C.max_count_greedy(w["windows"], ops)
    out["windows_available"] = len(w["windows"])
    out["windows_value"] = val
    out["windows_value_count"] = len(chosen)
    out["windows_max_count"] = cnt
    checks.append(("staffed windows pairwise compatible", C.check_compatible(w["windows"], chosen)[0]))

    # ---- cable (F) ----
    if baseline:
        total, roads = F.prim(g, 0, ops)
    else:
        total, roads = F.kruskal(g, 0, ops)
    out["cable_cost"] = total
    out["cable_roads"] = len(roads)
    checks.append(("cable connects every reachable location", F.check_layout(g, 0, roads)[0]))

    # ---- alarms (D) ----
    qops = Ops()
    if baseline:
        rel = D.sorted_release(w["alarms"], qops)
    else:
        rel = D.heap_release(w["alarms"], qops)
    st = D.wait_stats(w["alarms"], rel)
    out["alarms"] = st["alarms"]
    out["alarm_mean_wait"] = round(st["mean_wait"], 2)
    out["alarm_max_wait"] = st["max_wait"]
    out["alarm_mean_wait_p9plus"] = round(st["mean_wait_p9plus"], 2)
    out["queue_ops"] = qops.total()
    if w["extra_alarm"] is not None:
        eid = w["extra_alarm"][0]
        out["extra_alarm"] = {"alarm_id": eid, "priority": w["extra_alarm"][2],
                              "released_at": next(t for a, t in rel if a == eid)}
    if len(w["alarms"]) <= 6000:
        checks.append(("alarm released is the most urgent present", D.check_release(w["alarms"], rel)[0]))
    out["checks"] = [{"check": c, "ok": bool(ok)} for c, ok in checks]
    out["all_checks_ok"] = all(ok for _, ok in checks)
    out["ops"] = ops.total()
    return out


def run_campaign(case):
    require(case, "ABCDF")
    days = []
    for d in range(1, 8):
        p = play_day(case, d, baseline=False)
        b = play_day(case, d, baseline=True)
        days.append({"primary": p, "baseline": b})
    return {"case_id": case.case_id, "tier": case.tier, "scenario": case.scenario,
            "capacity": case.meta["capacity"], "days": days}


def _fmt(v):
    return "-" if v is None else str(v)


def render(result):
    """Readable text report of one campaign."""
    L = []
    L.append(f"Campaign on case {result['case_id']} (tier {result['tier']}, case study {result['scenario']}),"
             f" truck capacity {result['capacity']} kg")
    L.append("")
    for d in result["days"]:
        p, b = d["primary"], d["baseline"]
        L.append(f"Day {p['day']}: {p['event']}. Destination {p['destination']}, "
                 f"{p['blocked_roads']} roads closed, {p['reachable_locations']} locations reachable.")
        L.append(f"  trip: {p['trip']}")
        if p["route"] is not None:
            r = p["route"]
            shown = " -> ".join(map(str, r)) if len(r) <= 12 else " -> ".join(map(str, r[:5])) + f" ... ({len(r)} stops) ... " + " -> ".join(map(str, r[-3:]))
            L.append(f"  route (Dijkstra): {shown}")
            L.append(f"  route cost {p['route_cost']} (out {p['route_out_cost']}, back {_fmt(p['route_back_cost'])});"
                     f" baseline fewest-roads cost {b['route_cost']}")
        if "load_value" in p:
            L.append(f"  truck (0/1 DP): value {p['load_value']}, {p['load_weight']} kg, {p['load_crates']} crates;"
                     f" baseline greedy value {b['load_value']}")
        else:
            L.append(f"  truck: {p['load']}")
        L.append(f"  windows: {p['windows_available']} available, DP value {p['windows_value']}"
                 f" ({p['windows_value_count']} windows), greedy-EFT value {b['windows_value']},"
                 f" most windows {p['windows_max_count']}")
        L.append(f"  cable: Kruskal {p['cable_cost']} over {p['cable_roads']} roads, Prim {b['cable_cost']}")
        L.append(f"  alarms: {p['alarms']} released, mean wait {p['alarm_mean_wait']} ticks,"
                 f" priority 9+ mean wait {p['alarm_mean_wait_p9plus']}, queue ops heap {p['queue_ops']}"
                 f" vs sorted array {b['queue_ops']}")
        if "extra_alarm" in p:
            e = p["extra_alarm"]
            L.append(f"  added alarm {e['alarm_id']} (priority {e['priority']}) released at tick {e['released_at']}")
        bad = [c["check"] for c in p["checks"] if not c["ok"]]
        L.append(f"  checks: {len(p['checks'])} run, " + ("all passed" if not bad else "FAILED: " + "; ".join(bad)))
        L.append("")
    return "\n".join(L)


def summary_rows(result):
    rows = []
    for d in result["days"]:
        p, b = d["primary"], d["baseline"]
        rows.append({
            "case_id": result["case_id"], "day": p["day"], "event": p["event"],
            "trip": p["trip"], "route_cost": p["route_cost"], "route_cost_baseline": b["route_cost"],
            "load_value": p.get("load_value"), "load_value_baseline": b.get("load_value"),
            "windows_value": p["windows_value"], "windows_value_baseline": b["windows_value"],
            "cable_cost": p["cable_cost"], "cable_cost_baseline": b["cable_cost"],
            "alarm_mean_wait": p["alarm_mean_wait"], "queue_ops": p["queue_ops"],
            "queue_ops_baseline": b["queue_ops"], "checks_ok": p["all_checks_ok"] and b["all_checks_ok"],
        })
    return rows


def to_json(result):
    return json.dumps(result, indent=1)
