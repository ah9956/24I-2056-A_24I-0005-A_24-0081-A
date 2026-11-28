"""Measurement harness and input builders for the experiments.

Timing rule (Section 7.3): one discarded warm-up run, then the median of 5
runs with the interquartile range, single-threaded, data loading excluded.
A run longer than 5 minutes is stopped and recorded as DNF. If the warm-up
alone takes more than SLOW seconds we time one more run instead of five and
say so in the note column, so the slowest baselines do not take hours.
Memory is the tracemalloc peak of a separate run (the input is built before
tracing starts, so only memory beyond the input is counted).
"""
import csv
import gc
import os
import random
import signal
import statistics
import sys
import time
import tracemalloc

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(0)

from lifeline.loader import MasterData  # noqa: E402
from lifeline.ops import Ops  # noqa: E402

SEED = 45
DNF_SECONDS = 300
SLOW = 20.0
MEM_LIMIT = 8.0       # skip the tracemalloc run when a run takes longer than this

FIELDS = ["module", "experiment", "algorithm", "instance", "size", "size2", "time_s",
          "time_iqr_s", "ops", "mem_bytes", "status", "note"]


class Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise Timeout()


def timed(fn):
    """Run fn() once under the DNF alarm. Returns (seconds, result)."""
    old = signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(DNF_SECONDS)
    try:
        gc.collect()
        t0 = time.perf_counter()
        r = fn()
        return time.perf_counter() - t0, r
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


class Recorder:
    def __init__(self, path):
        self.path = path
        self.rows = []
        new = not os.path.exists(path)
        self.fh = open(path, "a", newline="")
        self.w = csv.DictWriter(self.fh, fieldnames=FIELDS)
        if new:
            self.w.writeheader()

    def add(self, **row):
        full = {k: row.get(k, "") for k in FIELDS}
        self.rows.append(full)
        self.w.writerow(full)
        self.fh.flush()
        t = full["time_s"]
        print(f"  {full['experiment']:7s} {full['algorithm']:22s} size={full['size']:>8} "
              f"time={t if t == '' else f'{float(t):.4f}'} ops={full['ops']} {full['status']} {full['note']}",
              flush=True)


def measure(rec, module, experiment, algorithm, instance, size, run, size2="",
            ops_name=None, note="", memory=True, skip=False, skip_note=""):
    """run(ops) does the work. ops_name picks the counter reported (None = total).
    Returns the median time, or None for DNF / skipped."""
    if skip:
        rec.add(module=module, experiment=experiment, algorithm=algorithm, instance=instance,
                size=size, size2=size2, status="DNF", note=skip_note)
        return None
    ops = Ops()
    try:
        warm, _ = timed(lambda: run(ops))
    except Timeout:
        rec.add(module=module, experiment=experiment, algorithm=algorithm, instance=instance,
                size=size, size2=size2, status="DNF", note=f"warm-up passed {DNF_SECONDS} s")
        return None
    count = ops.total(ops_name) if ops_name else ops.total()
    reps = 1 if warm > SLOW else 5
    times = []
    try:
        for _ in range(reps):
            t, _ = timed(lambda: run(Ops()))
            times.append(t)
    except Timeout:
        rec.add(module=module, experiment=experiment, algorithm=algorithm, instance=instance,
                size=size, size2=size2, status="DNF", note=f"run passed {DNF_SECONDS} s")
        return None
    med = statistics.median(times)
    if len(times) >= 4:
        q = statistics.quantiles(times, n=4, method="inclusive")
        iqr = q[2] - q[0]
    else:
        iqr = 0.0
    mem = ""
    if memory and med < MEM_LIMIT:
        gc.collect()
        tracemalloc.start()
        run(Ops())
        mem = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    if reps == 1:
        note = (note + "; " if note else "") + f"slow: warm-up {warm:.1f} s, median of 1 run"
    rec.add(module=module, experiment=experiment, algorithm=algorithm, instance=instance,
            size=size, size2=size2, time_s=f"{med:.6f}", time_iqr_s=f"{iqr:.6f}", ops=count,
            mem_bytes=mem, status="OK", note=note)
    return med


# ---------------- input builders (Section 4.3) ----------------

_MD = None


def md():
    global _MD
    if _MD is None:
        _MD = MasterData()
    return _MD


def consecutive_cases(tier=None, start=None):
    """Master order from position (seed mod 7), optionally one tier only."""
    ids = md().case_ids(tier)
    s = SEED % 7 if start is None else start
    return ids[s:] + ids[:s]


def pool_crates(n, tier="M"):
    out = []
    for cid in consecutive_cases(tier):
        for row in md().load(cid, ["crates"]).crates:
            out.append((len(out) + 1,) + row[1:])
            if len(out) == n:
                return out
    raise ValueError("not enough crates")


def pool_windows(n, tier="L"):
    out = []
    for i, cid in enumerate(consecutive_cases(tier)):
        for wid, s, f, v in md().load(cid, ["windows"]).windows:
            out.append((len(out) + 1, s + 1440 * i, f + 1440 * i, v))
            if len(out) == n:
                return out
    raise ValueError("not enough windows")


def pool_alarms(n, tier="L"):
    out = []
    shift = 0
    for cid in consecutive_cases(tier):
        al = md().load(cid, ["incidents"]).incidents
        for aid, t, p in al:
            out.append((len(out) + 1, t + shift, p))
            if len(out) == n:
                return out
        shift = out[-1][1] + 1
    raise ValueError("not enough alarms")


def pool_sites(n, tier="L"):
    out = []
    for i, cid in enumerate(consecutive_cases(tier)):
        dx, dy = 1000 * (i % 100), 1000 * (i // 100)
        for sno, x, y in md().load(cid, ["sites"]).sites:
            out.append((len(out), x + dx, y + dy))
            if len(out) == n:
                return out
    raise ValueError("not enough sites")


def pool_log(n, tier="L", case_no=None):
    parts = []
    total = 0
    ids = consecutive_cases(tier)
    if case_no is not None:
        ids = [c for c in ids if md().meta(c)["case_no"] == case_no]
    for cid in ids:
        t = md().load(cid, ["radio_log"]).radio_log
        parts.append(t)
        total += len(t) + 1
        if total >= n:
            return "_".join(parts)[:n]
    raise ValueError("not enough log")


def synthetic_graph(V, extra_per_node=1.0, seed=SEED):
    """Section 4.3: random spanning tree plus extra roads, minutes 1..60,
    penalties from {0, 1, 2, 4, 6}. Cable cost 1..100 for module F."""
    r = random.Random(seed * 1_000_003 + V)
    pairs = set()
    for v in range(1, V):
        pairs.add((r.randrange(v), v))
    target = V - 1 + int(extra_per_node * V)
    while len(pairs) < target:
        u, v = r.randrange(V), r.randrange(V)
        if u != v:
            pairs.add((min(u, v), max(u, v)))
    roads = [(no, u, v, r.randint(1, 60), r.randint(1, 100)) for no, (u, v) in enumerate(sorted(pairs))]
    pen = [0] + [r.choice((0, 1, 2, 4, 6)) for _ in range(V - 1)]
    return roads, pen


def geometric(lo, ratio, k):
    return [int(round(lo * ratio ** i)) for i in range(k)]
