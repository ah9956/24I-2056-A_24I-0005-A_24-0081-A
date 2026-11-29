"""Web interface for the LIFELINE engine (bonus, Section 11).

Starts a small local web server (standard library only) that calls the engine's own modules and shows
the results in the browser: case picker, seven-day campaign with a map of the day's routes and closed
roads, truck load, rescue windows, alarm backlog, per-module results and the experiment evidence.

    python run.py ui                 # then open http://127.0.0.1:8000
    python ui/server.py --port 8080

The server only reads the master dataset and the results folder. It never changes them. All
decisions come from src/lifeline; this file only turns them into JSON for the page.
"""
import argparse
import json
import mimetypes
import os
import re
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from lifeline.loader import MasterData, DataError, MASTER_VERSION, verify_checksums  # noqa: E402
from lifeline.validation import ValidationError, validate  # noqa: E402
from lifeline.campaign import run_campaign, day_world, CALENDAR  # noqa: E402
from lifeline.case_report import case_report  # noqa: E402
from lifeline.modules import inventory as A, routes as B, scheduling as C, equeue as D, cable as F  # noqa: E402

GROUP_SEED = 45
STUDIES = {1: "Delta Flood", 2: "Mountain Earthquake", 3: "Coastal Cyclone",
           4: "Urban Flash Flood", 5: "Landslide Corridor", 6: "Outbreak Camp"}
TRAPS = {"46": "Dock-order trap", "47": "Best-looking-crate trap",
         "48": "Shortest-looks-cheapest trap", "49": "Near-miss trap"}

LOCK = threading.RLock()
_state = {"md": None, "error": None}
_cases = {}        # case_id -> Case (small cache)
_campaigns = {}    # case_id -> campaign result
_reports = {}      # case_id -> module lines


# ----------------------------------------------------------------- data access
def master():
    with LOCK:
        if _state["md"] is None:
            try:
                _state["md"] = MasterData()
                _state["error"] = None
            except DataError as e:
                _state["error"] = str(e)
                raise
        return _state["md"]


def get_case(cid):
    md = master()
    if cid not in md.case_rows:
        raise DataError(f"case {cid} is not in {MASTER_VERSION}")
    with LOCK:
        if cid not in _cases:
            if len(_cases) >= 6:
                _cases.pop(next(iter(_cases)))
            _cases[cid] = md.load(cid)
        return _cases[cid]


def study_of(row):
    try:
        return int(row["scenario"])
    except (KeyError, ValueError):
        return 0


def case_label(cid, row):
    no = cid.split("-")[-1]
    return TRAPS.get(no) if row["tier"] == "X" and no in TRAPS else None


# ----------------------------------------------------------------- API handlers
def api_status():
    try:
        md = master()
    except DataError as e:
        return {"ok": False, "error": str(e),
                "hint": "Download the master dataset, unzip it into Data_Phase2/ at the project root "
                        "(or set LIFELINE_DATA) and reload this page."}
    tiers = {}
    for row in md.case_rows.values():
        tiers[row["tier"]] = tiers.get(row["tier"], 0) + 1
    defaults = [md.sample(t, 1, GROUP_SEED)[0] for t in ("S", "M", "L", "X")]
    for c in ("45-47", "45-48"):
        if c in md.case_rows and c not in defaults:
            defaults.append(c)
    return {"ok": True, "version": MASTER_VERSION, "cases": len(md.case_rows), "tiers": tiers,
            "group_seed": GROUP_SEED, "defaults": defaults, "studies": STUDIES}


def api_cases():
    md = master()
    rows = []
    for cid, row in md.case_rows.items():
        rows.append({"id": cid, "tier": row["tier"], "study": study_of(row),
                     "group": row.get("group_no", ""), "trap": case_label(cid, row)})
    return {"cases": rows}


def api_checksums():
    res = verify_checksums()
    return {"files": [{"name": n, "ok": ok} for n, ok in res],
            "ok": all(ok for _, ok in res)}


def api_case(cid):
    case = get_case(cid)
    m = case.meta
    issues = validate(case)
    return {"id": cid, "tier": case.tier, "scenario": case.scenario,
            "study": STUDIES.get(case.scenario, "?"),
            "trap": case_label(cid, master().case_rows[cid]),
            "capacity": m["capacity"],
            "targets": [m["target_0"], m["target_1"], m["target_2"]],
            "counts": {"crates": len(case.crates), "locations": len(case.locations),
                       "roads": len(case.roads), "waves": len(case.waves),
                       "windows": len(case.windows), "alarms": len(case.incidents),
                       "radio symbols": len(case.radio_log), "sites": len(case.sites)},
            "issues": [str(i) for i in issues]}


def api_campaign(cid):
    case = get_case(cid)
    with LOCK:
        if cid not in _campaigns:
            _campaigns[cid] = run_campaign(case)
    res = _campaigns[cid]
    res = dict(res)
    res["calendar"] = {str(d): s["event"] for d, s in CALENDAR.items()}
    return res


def _edge_key(a, b):
    return (a, b) if a < b else (b, a)


def api_day(cid, day):
    """Everything the page needs to draw one day: the map, the load, the windows and the alarms."""
    case = get_case(cid)
    if day not in CALENDAR:
        raise DataError("day must be 1 to 7")
    w = day_world(case, day)
    g, dest, spec = w["graph"], w["dest"], w["spec"]
    W = case.meta["capacity"]
    one_way = bool(spec.get("one_way"))
    hops, hpar = B.bfs(g, 0)
    out = {"day": day, "event": spec["event"], "destination": dest, "capacity": W,
           "reachable": sum(1 for h in hops if h >= 0), "locations": g.V,
           "blocked": len(w["blocked"]), "one_way": one_way}

    # ---- routes ----
    route_out = route_back = fewest = None
    if hops[dest] >= 0:
        dist, par = B.dijkstra(g, 0)
        route_out = B.path_to(par, 0, dest)
        fewest = B.path_to(hpar, 0, dest)
        out["cost_out"] = dist[dest]
        out["fewest_cost"] = B.route_cost(g, fewest)
        if not one_way:
            d2, p2 = B.dijkstra(g, dest)
            route_back = B.path_to(p2, dest, 0)
            out["cost_back"] = d2[0]
    out["route_out"], out["route_back"], out["fewest"] = route_out, route_back, fewest

    # ---- cable layout over everything reachable from HQ ----
    total, cable_roads = F.kruskal(g, 0)
    cable_set = set(cable_roads)
    out["cable_total"] = total

    # ---- map: choose which nodes to draw ----
    live_minutes = {no: m for no, u, v, m, c in g.live_roads}
    all_adj = [[] for _ in range(g.V)]
    for no, u, v, m, c in case.roads:
        all_adj[u].append(v)
        all_adj[v].append(u)
    seeds = []
    for r in (route_out, route_back, fewest):
        for x in (r or []):
            if x not in seeds:
                seeds.append(x)
    for x in (0, dest):
        if x not in seeds:
            seeds.append(x)
    cap = max(150, len(seeds) + 40)
    shown = set(seeds)
    frontier = list(seeds)
    while frontier and len(shown) < cap:
        nxt = []
        for u in frontier:
            for v in sorted(all_adj[u]):
                if v not in shown and len(shown) < cap:
                    shown.add(v)
                    nxt.append(v)
        frontier = nxt
    pair = {}
    for r, key in ((route_out, "o"), (route_back, "b"), (fewest, "f")):
        for a, b in zip(r or [], (r or [])[1:]):
            pair.setdefault(_edge_key(a, b), set()).add(key)
    blocked = set(w["blocked"])
    edges = []
    for no, u, v, m, c in case.roads:
        if u in shown and v in shown:
            edges.append({"no": no, "u": u, "v": v, "m": live_minutes.get(no, m),
                          "closed": no in blocked, "cable": no in cable_set,
                          "r": "".join(sorted(pair.get(_edge_key(u, v), ())))})
    types = {l[0]: l[1] for l in case.locations}
    out["nodes"] = [{"id": i, "type": types[i], "pen": g.penalty[i]} for i in sorted(shown)]
    out["edges"] = edges
    out["map_partial"] = len(shown) < g.V

    # ---- truck ----
    if spec.get("no_load"):
        out["truck"] = {"note": "No loading on the evacuation day."}
    elif route_out is None:
        out["truck"] = {"note": "No trip today, so the truck stays in the depot."}
    else:
        cr = w["crates"]
        cat = {c[0]: c[1] for c in case.crates}
        base_value = {c[0]: c[3] for c in case.crates}
        tv, tw, chosen = A.knapsack_dp(cr, W)
        gv, gw, gchosen = A.greedy_ratio(cr, W)
        by = {c[0]: c for c in cr}

        def pack(ids):
            return sorted(({"id": i, "cat": cat[i], "w": by[i][1], "v": by[i][2]} for i in ids),
                          key=lambda c: (-c["v"] * 1000 // c["w"], c["id"]))
        out["truck"] = {"dp": {"value": tv, "weight": tw, "crates": pack(chosen)},
                        "greedy": {"value": gv, "weight": gw, "crates": pack(gchosen)},
                        "total_crates": len(cr), "base_value_dp": sum(base_value[i] for i in chosen)}

    # ---- windows ----
    avail = w["windows"]
    av_ids = {x[0] for x in avail}
    dp_v, dp_ids = C.max_value_dp(avail)
    gr_v, gr_ids = C.value_greedy_eft(avail)
    cnt, cnt_ids = C.max_count_greedy(avail)
    out["windows"] = {"all": [{"id": x[0], "s": x[1], "f": x[2], "v": x[3], "off": x[0] not in av_ids}
                              for x in case.windows],
                      "dp": {"value": dp_v, "ids": sorted(dp_ids)},
                      "greedy": {"value": gr_v, "ids": sorted(gr_ids)},
                      "count": {"n": cnt, "ids": sorted(cnt_ids)}}

    # ---- alarms ----
    rel = D.heap_release(w["alarms"])
    by_a = {a[0]: a for a in w["alarms"]}
    last = rel[-1][1] if rel else 0
    arr = {}
    for a in w["alarms"]:
        arr[a[1]] = arr.get(a[1], 0) + 1
    done = {}
    for aid, t in rel:
        done[t] = done.get(t, 0) + 1
    step = max(1, (last + 1) // 160)
    series, waiting = [], 0
    for t in range(0, last + 1):
        waiting += arr.get(t, 0) - done.get(t, 0)
        if t % step == 0 or t == last:
            series.append([t, waiting])
    per = {}
    for aid, t in rel:
        pr = by_a[aid][2]
        s = per.setdefault(pr, [0, 0, 0])
        s[0] += 1
        s[1] += t - by_a[aid][1]
        s[2] = max(s[2], t - by_a[aid][1])
    out["alarms"] = {"count": len(rel), "last_tick": last,
                     "backlog": series,
                     "by_priority": [{"p": p, "n": s[0], "mean": s[1] / s[0], "max": s[2]}
                                     for p, s in sorted(per.items())],
                     "extra": ({"id": w["extra_alarm"][0], "priority": w["extra_alarm"][2],
                                "released": next(t for a, t in rel if a == w["extra_alarm"][0])}
                               if w["extra_alarm"] else None)}
    return out


MODULE_NAMES = {"A": "Relief inventory", "B": "Route planning", "C": "Rescue scheduling",
                "D": "Emergency queue", "E": "Radio logs", "F": "Network planning",
                "G": "Chains and cuts", "H": "Hard planning", "I": "Nearest sites and checksums"}


def api_modules(cid):
    case = get_case(cid)
    with LOCK:
        if cid not in _reports:
            _reports[cid] = case_report(case)
    lines = _reports[cid].split("\n")
    groups = {}
    header, notes = lines[0], []
    for ln in lines[1:]:
        m = re.match(r"^([A-I])  (.*)$", ln)
        if m:
            groups.setdefault(m.group(1), []).append(m.group(2))
        else:
            notes.append(ln)
    return {"header": header, "notes": notes,
            "modules": [{"letter": k, "name": MODULE_NAMES[k], "lines": groups[k]}
                        for k in sorted(groups)]}


PLOT_TITLES = {
    "A1_knapsack_time": "A1 Truck loading: DP vs ratio greedy, time",
    "A2_knapsack_bruteforce": "A2 Truck loading: DP vs brute force",
    "B1_routes_time": "B1 Routes: Dijkstra vs Bellman-Ford vs BFS, time",
    "B1_routes_ops": "B1 Routes: counted operations",
    "C1_windows_time": "C1 Rescue windows: weighted DP vs greedy, time",
    "D1_queue_time": "D1 Alarm queue: heap, sorted array, buckets, time",
    "D1_queue_ops": "D1 Alarm queue: counted operations",
    "E1_search_normal": "E1 Phrase search on normal logs, time",
    "E1_search_ops": "E1 Phrase search: character comparisons",
    "E1t_search_trap": "E1t Phrase search on the near-miss trap",
    "E2_edit_dp": "E2 Edit distance DP",
    "E2r_edit_recursive": "E2r Edit distance: table vs plain recursion",
    "E3_huffman": "E3 Huffman vs fixed-length code",
    "F1_cable_time": "F1 Cable layout: Kruskal vs Prim, time",
    "G1_chain": "G1 Matrix-chain DP",
    "G1b_chain_brute": "G1b Matrix chain: DP vs every bracketing",
    "G2_drum": "G2 Drum cutting: DP vs density greedy",
    "H1_sat": "H1 Safety rules: DPLL vs brute force",
    "H2_subset": "H2 Rations: subset-sum DP vs brute force",
    "H3_tour_exact": "H3 Tour: Held-Karp",
    "H3h_tour_heuristic": "H3h Tour: nearest neighbour + 2-opt",
    "H4_cover": "H4 Sensor cover: bounded search tree",
    "I1_closest": "I1 Closest pair: divide and conquer vs all pairs",
    "I2_multiply": "I2 Long numbers: Karatsuba vs schoolbook",
    "S1_dock_order": "S1 Sorting on the dock-order trap",
    "quality_baselines": "Solution quality of the baselines",
}


def read_text(path, limit=20000):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def api_evidence():
    res = os.path.join(ROOT, "results")
    plots_dir = os.path.join(res, "plots")
    plots = []
    if os.path.isdir(plots_dir):
        for f in sorted(os.listdir(plots_dir)):
            if f.endswith(".png"):
                stem = f[:-4]
                plots.append({"file": f, "title": PLOT_TITLES.get(stem, stem.replace("_", " "))})
    tests = read_text(os.path.join(res, "test_report.txt"), 200000)
    ran = re.search(r"Ran (\d+) tests? in ([\d.]+)s", tests)
    status = "OK" if re.search(r"^OK\s*$", tests, re.M) else ("FAILED" if "FAILED" in tests else "unknown")
    return {"plots": plots,
            "tests": {"ran": int(ran.group(1)) if ran else None,
                      "seconds": float(ran.group(2)) if ran else None, "status": status},
            "fault_injection": read_text(os.path.join(res, "fault_injection.txt")),
            "comparison": read_text(os.path.join(res, "comparison_tables.md")),
            "hardware": read_text(os.path.join(res, "hardware.txt"), 3000)}


# ----------------------------------------------------------------- HTTP plumbing
ROUTES = [
    (r"^/api/status$", lambda m: api_status()),
    (r"^/api/cases$", lambda m: api_cases()),
    (r"^/api/checksums$", lambda m: api_checksums()),
    (r"^/api/evidence$", lambda m: api_evidence()),
    (r"^/api/case/([\w-]+)$", lambda m: api_case(m.group(1))),
    (r"^/api/campaign/([\w-]+)$", lambda m: api_campaign(m.group(1))),
    (r"^/api/day/([\w-]+)/(\d)$", lambda m: api_day(m.group(1), int(m.group(2)))),
    (r"^/api/modules/([\w-]+)$", lambda m: api_modules(m.group(1))),
]


class Handler(BaseHTTPRequestHandler):
    server_version = "LifelineUI/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("  %s\n" % (fmt % args))

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj).encode(), "application/json; charset=utf-8")

    def _file(self, base, rel):
        base = os.path.realpath(base)
        path = os.path.realpath(os.path.join(base, rel))
        if not path.startswith(base + os.sep) or not os.path.isfile(path):
            return self._json(404, {"error": "not found"})
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        with open(path, "rb") as fh:
            self._send(200, fh.read(), ctype)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path in ("/", "/index.html"):
            return self._file(os.path.join(HERE, "static"), "index.html")
        if path.startswith("/plots/"):
            return self._file(os.path.join(ROOT, "results", "plots"), path[len("/plots/"):])
        for pattern, fn in ROUTES:
            m = re.match(pattern, path)
            if m:
                try:
                    return self._json(200, fn(m))
                except DataError as e:
                    return self._json(404 if "not in" in str(e) else 503, {"error": str(e)})
                except ValidationError as e:
                    return self._json(422, {"error": "The case did not pass the validation layer: " + str(e),
                                            "issues": [str(i) for i in e.issues]})
                except Exception as e:  # keep the UI alive and say what happened
                    traceback.print_exc()
                    return self._json(500, {"error": f"{type(e).__name__}: {e}"})
        self._json(404, {"error": "not found"})


def main(argv=None):
    ap = argparse.ArgumentParser(description="LIFELINE web interface")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args(argv)
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"LIFELINE interface: http://{args.host}:{args.port}   (Ctrl+C to stop)")
    try:
        master()
        print(f"dataset {MASTER_VERSION} found.")
    except DataError as e:
        print(f"warning: {e}\nthe page will show setup instructions until the data is in place.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
