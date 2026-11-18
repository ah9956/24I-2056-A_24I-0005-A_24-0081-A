"""Validation layer between the loader and the decision modules.

The master data passed the staff checks, but the engine still checks what
each module depends on before it runs. A module never receives data that
would make it crash or return a plausible but wrong answer: problems are
reported as Issue objects, and fatal ones stop that module only.

This is not the full Iteration 1 validator. It checks the contract each
algorithm relies on (ids, ranges, references, orderings).
"""
from dataclasses import dataclass

ALPHABET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


@dataclass
class Issue:
    module: str
    fatal: bool
    msg: str

    def __str__(self):
        return f"[{self.module}{' FATAL' if self.fatal else ''}] {self.msg}"


class ValidationError(Exception):
    def __init__(self, issues):
        self.issues = issues
        super().__init__("; ".join(str(i) for i in issues))


def check_crates(case):
    out = []
    ids = [c[0] for c in case.crates]
    if ids != list(range(1, len(ids) + 1)):
        out.append(Issue("A", True, "crate_id is not 1..n"))
    for cid, cat, w, v, exp, serial in case.crates:
        if not (0 <= cat <= 4):
            out.append(Issue("A", True, f"crate {cid} has category {cat}"))
        if w <= 0:
            out.append(Issue("A", True, f"crate {cid} has weight {w} (must be positive)"))
        if v < 0:
            out.append(Issue("A", True, f"crate {cid} has negative value"))
        if serial <= 0:
            out.append(Issue("I", True, f"crate {cid} has serial {serial}"))
    if case.meta.get("capacity", 0) < 0:
        out.append(Issue("A", True, "negative capacity"))
    return out


def check_network(case):
    out = []
    V = len(case.locations)
    if V == 0:
        return [Issue("B", True, "no locations")]
    if [l[0] for l in case.locations] != list(range(V)):
        out.append(Issue("B", True, "loc_id is not 0..V-1"))
    if case.locations[0][1] != "D":
        out.append(Issue("B", False, "location 0 is not the depot"))
    for lid, typ, pen in case.locations:
        if pen < 0:
            out.append(Issue("B", True, f"location {lid} has negative penalty"))
    nos = [r[0] for r in case.roads]
    if nos != list(range(len(nos))):
        out.append(Issue("B", True, "road_no is not 0..E-1"))
    for no, u, v, minutes, cable in case.roads:
        if not (0 <= u < V and 0 <= v < V) or u == v:
            out.append(Issue("B", True, f"road {no} has a bad end ({u}, {v})"))
        if minutes <= 0:
            out.append(Issue("B", True, f"road {no} has minutes {minutes}; Dijkstra needs positive costs"))
    E = len(case.roads)
    seen = set()
    for w in case.waves:
        for r in w:
            if not (0 <= r < E):
                out.append(Issue("B", True, f"wave refers to road {r} that does not exist"))
            if r in seen:
                out.append(Issue("B", False, f"road {r} is in two waves"))
            seen.add(r)
    for k in ("target_0", "target_1", "target_2"):
        t = case.meta.get(k, -1)
        if not (0 <= t < V):
            out.append(Issue("B", True, f"{k} = {t} is not a location"))
    return out


def check_windows(case):
    out = []
    for wid, s, f, v in case.windows:
        if not s < f:
            out.append(Issue("C", True, f"window {wid} has start >= finish"))
        if v < 0:
            out.append(Issue("C", True, f"window {wid} has negative value"))
    return out


def check_incidents(case):
    out = []
    prev = -1
    for aid, tick, pr in case.incidents:
        if tick < prev:
            out.append(Issue("D", True, f"tick goes down at alarm {aid}"))
            break
        prev = tick
        if not 1 <= pr <= 10:
            out.append(Issue("D", True, f"alarm {aid} has priority {pr}"))
    return out


def check_radio(case):
    out = []
    bad = set(case.radio_log) - ALPHABET
    if bad:
        out.append(Issue("E", True, f"log has symbols outside the alphabet: {sorted(bad)[:5]}"))
    for no, p, cnt in case.radio_patterns:
        if not p:
            out.append(Issue("E", True, f"pattern {no} is empty"))
    return out


def check_pipeline(case):
    out = []
    if len(case.pipeline_dims) < 2:
        out.append(Issue("G", True, "fewer than two pipeline dims"))
    if any(d <= 0 for d in case.pipeline_dims):
        out.append(Issue("G", True, "non-positive matrix dimension"))
    if any(p < 0 for p in case.drum_prices[1:]):
        out.append(Issue("G", True, "negative drum price"))
    return out


def check_hard(case):
    out = []
    n = case.meta.get("safety_vars", 0)
    for i, rule in enumerate(case.safety_rules, 1):
        for lit in rule:
            if lit == 0 or abs(lit) > n:
                out.append(Issue("H", True, f"rule {i} uses switch {lit} outside 1..{n}"))
                break
    sn = case.meta.get("sensor_nodes", 0)
    for u, v in case.sensor_edges:
        if not (0 <= u < sn and 0 <= v < sn) or u == v:
            out.append(Issue("H", True, f"sensor edge ({u}, {v}) is not valid"))
            break
    if any(v <= 0 for _, v, _ in case.rations):
        out.append(Issue("H", True, "ration value must be positive"))
    return out


def check_sites(case):
    out = []
    if [s[0] for s in case.sites] != list(range(len(case.sites))):
        out.append(Issue("I", True, "site_no is not 0..n-1"))
    if len(case.sites) < 2:
        out.append(Issue("I", True, "fewer than two sites"))
    return out


CHECKS = {
    "A": check_crates, "B": check_network, "F": check_network,
    "C": check_windows, "D": check_incidents, "E": check_radio,
    "G": check_pipeline, "H": check_hard, "I": check_sites,
}


def validate(case, modules="ABCDEFGHI"):
    issues = []
    done = set()
    for m in modules:
        fn = CHECKS[m]
        if fn in done:
            continue
        done.add(fn)
        issues.extend(fn(case))
    return issues


def require(case, modules):
    """Raise ValidationError if any fatal issue touches these modules."""
    fatal = [i for i in validate(case, modules) if i.fatal]
    if fatal:
        raise ValidationError(fatal)
