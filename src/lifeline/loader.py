"""Data loader for the master dataset (release v1, one CSV per table).

The large CSVs are hundreds of MB in total, so we never load a whole table
for one case. On first use the loader scans every table once and records,
for each case_id, the byte range of its rows. That index is cached as JSON in
data/cache/, and later loads seek straight to the rows they need.

The rows of one case are contiguous in every table (checked when the index
is built). If that ever stops being true the index builder raises an error
instead of silently mixing cases.
"""
import csv
import hashlib
import io
import json
import os
from dataclasses import dataclass, field

TABLES = [
    "cases", "crates", "locations", "roads", "waves", "radio_log",
    "radio_patterns", "radio_reports", "windows", "incidents", "sites", "tour",
    "pipeline_dims", "drum_prices", "sensor_edges", "sensor_cover",
    "safety_rules", "safety_planted", "rations", "claims",
]

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_DATA = os.environ.get("LIFELINE_DATA", os.path.join(ROOT, "Data_Phase2"))
CACHE_DIR = os.environ.get("LIFELINE_CACHE", os.path.join(ROOT, "data", "cache"))
MASTER_VERSION = "master_release_v1"


class DataError(Exception):
    """Raised for a missing file, a broken index or a case that is not there."""


@dataclass
class Case:
    case_id: str
    meta: dict
    crates: list = field(default_factory=list)          # (crate_id, cat, weight, value, expiry, serial)
    locations: list = field(default_factory=list)       # (loc_id, type, penalty)
    roads: list = field(default_factory=list)           # (road_no, u, v, minutes, cable)
    waves: list = field(default_factory=list)           # list of lists of road_no, index = wave_no
    radio_log: str = ""
    radio_patterns: list = field(default_factory=list)  # (pattern_no, pattern, count)
    radio_reports: list = field(default_factory=list)   # (report_a, report_b)
    windows: list = field(default_factory=list)         # (window_id, start, finish, value)
    incidents: list = field(default_factory=list)       # (alarm_id, tick, priority)
    sites: list = field(default_factory=list)           # (site_no, x, y)
    tour: list = field(default_factory=list)            # site_no in step order
    pipeline_dims: list = field(default_factory=list)   # dims in idx order
    drum_prices: list = field(default_factory=list)     # price[j] for j = 1..L, index 0 unused
    sensor_edges: list = field(default_factory=list)    # (u, v)
    sensor_cover: list = field(default_factory=list)    # nodes
    safety_rules: list = field(default_factory=list)    # (l1, l2, l3)
    safety_planted: dict = field(default_factory=dict)  # switch -> 0/1
    rations: list = field(default_factory=list)         # (item, value, planted)
    claims: dict = None                                  # tier S only

    @property
    def tier(self):
        return self.meta["tier"]

    @property
    def scenario(self):
        return self.meta["scenario"]


def _ints(row, idx):
    return tuple(int(row[i]) for i in idx)


class MasterData:
    """Random access to the master dataset by case_id."""

    def __init__(self, data_dir=None, cache_dir=None):
        self.data_dir = os.path.abspath(data_dir or DEFAULT_DATA)
        self.cache_dir = os.path.abspath(cache_dir or CACHE_DIR)
        if not os.path.isdir(self.data_dir):
            raise DataError(f"data directory not found: {self.data_dir}. "
                            "Put the master CSVs there or set LIFELINE_DATA.")
        missing = [t for t in TABLES if not os.path.exists(self._path(t))]
        if missing:
            raise DataError("missing tables: " + ", ".join(missing))
        self.index = self._load_or_build_index()
        self.case_rows = self._read_cases_table()
        self.order = list(self.case_rows.keys())   # master order

    def _path(self, table):
        return os.path.join(self.data_dir, table + ".csv")

    # ---------- index ----------
    def _fingerprint(self):
        parts = []
        for t in TABLES:
            st = os.stat(self._path(t))
            parts.append(f"{t}:{st.st_size}")
        return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]

    def _load_or_build_index(self):
        fp = self._fingerprint()
        path = os.path.join(self.cache_dir, f"index_{fp}.json")
        if os.path.exists(path):
            with open(path) as fh:
                return json.load(fh)
        index = {}
        for t in TABLES:
            index[t] = self._scan(t)
        os.makedirs(self.cache_dir, exist_ok=True)
        with open(path, "w") as fh:
            json.dump(index, fh)
        return index

    def _scan(self, table):
        spans = {}
        with open(self._path(table), "rb") as fh:
            header = fh.readline()
            pos = len(header)
            cur = None
            start = pos
            for line in fh:
                cid = line[: line.index(b",")].decode()
                if cid != cur:
                    if cur is not None:
                        spans[cur] = [start, pos]
                    if cid in spans:
                        raise DataError(f"{table}: rows of {cid} are not contiguous")
                    cur = cid
                    start = pos
                pos += len(line)
            if cur is not None:
                spans[cur] = [start, pos]
        return {"header": header.decode().strip(), "spans": spans}

    def _rows(self, table, case_id):
        info = self.index[table]
        span = info["spans"].get(case_id)
        if span is None:
            return []
        with open(self._path(table), "rb") as fh:
            fh.seek(span[0])
            blob = fh.read(span[1] - span[0]).decode()
        return list(csv.reader(io.StringIO(blob)))

    def columns(self, table):
        return self.index[table]["header"].split(",")

    def _read_cases_table(self):
        out = {}
        with open(self._path("cases")) as fh:
            for row in csv.DictReader(fh):
                out[row["case_id"]] = row
        return out

    # ---------- public ----------
    def case_ids(self, tier=None):
        if tier is None:
            return list(self.order)
        return [c for c in self.order if self.case_rows[c]["tier"] == tier]

    def sample(self, tier, n, seed):
        """Section 4.3: positions s mod 7, s mod 7 + 7, ... of the tier, first n."""
        ids = self.case_ids(tier)
        start = seed % 7
        return ids[start::7][:n]

    def meta(self, case_id):
        row = self.case_rows.get(case_id)
        if row is None:
            raise DataError(f"case {case_id} is not in {MASTER_VERSION}")
        m = {}
        for k, v in row.items():
            # group_no is not always a number (one group is "43R")
            if k in ("case_id", "tier", "orig_case_id", "group_no"):
                m[k] = v
            else:
                try:
                    m[k] = int(v)
                except ValueError:
                    m[k] = v
        return m

    def load(self, case_id, tables=None):
        """Load one case. tables limits which modules are read (default all)."""
        meta = self.meta(case_id)
        want = set(tables) if tables else set(TABLES)
        c = Case(case_id=case_id, meta=meta)
        if "crates" in want:
            c.crates = [_ints(r, (1, 2, 3, 4, 5, 6)) for r in self._rows("crates", case_id)]
        if "locations" in want:
            c.locations = [(int(r[1]), r[2], int(r[3])) for r in self._rows("locations", case_id)]
        if "roads" in want:
            c.roads = [_ints(r, (1, 2, 3, 4, 5)) for r in self._rows("roads", case_id)]
        if "waves" in want:
            waves = {}
            for r in self._rows("waves", case_id):
                waves.setdefault(int(r[1]), []).append(int(r[2]))
            c.waves = [waves[k] for k in sorted(waves)]
        if "radio_log" in want:
            parts = sorted((int(r[1]), r[2]) for r in self._rows("radio_log", case_id))
            c.radio_log = "".join(t for _, t in parts)
        if "radio_patterns" in want:
            c.radio_patterns = [(int(r[1]), r[2], int(r[3])) for r in self._rows("radio_patterns", case_id)]
        if "radio_reports" in want:
            c.radio_reports = [(r[1], r[2]) for r in self._rows("radio_reports", case_id)]
        if "windows" in want:
            c.windows = [_ints(r, (1, 2, 3, 4)) for r in self._rows("windows", case_id)]
        if "incidents" in want:
            c.incidents = [_ints(r, (1, 2, 3)) for r in self._rows("incidents", case_id)]
        if "sites" in want:
            c.sites = [_ints(r, (1, 2, 3)) for r in self._rows("sites", case_id)]
        if "tour" in want:
            c.tour = [int(r[2]) for r in sorted(self._rows("tour", case_id), key=lambda r: int(r[1]))]
        if "pipeline_dims" in want:
            c.pipeline_dims = [int(r[2]) for r in sorted(self._rows("pipeline_dims", case_id), key=lambda r: int(r[1]))]
        if "drum_prices" in want:
            rows = sorted(_ints(r, (1, 2)) for r in self._rows("drum_prices", case_id))
            c.drum_prices = [0] + [p for _, p in rows]
        if "sensor_edges" in want:
            c.sensor_edges = [_ints(r, (1, 2)) for r in self._rows("sensor_edges", case_id)]
        if "sensor_cover" in want:
            c.sensor_cover = [int(r[1]) for r in self._rows("sensor_cover", case_id)]
        if "safety_rules" in want:
            c.safety_rules = [_ints(r, (2, 3, 4)) for r in self._rows("safety_rules", case_id)]
        if "safety_planted" in want:
            c.safety_planted = {int(r[1]): int(r[2]) for r in self._rows("safety_planted", case_id)}
        if "rations" in want:
            c.rations = [_ints(r, (1, 2, 3)) for r in self._rows("rations", case_id)]
        if "claims" in want:
            rows = self._rows("claims", case_id)
            if rows:
                cols = self.columns("claims")
                c.claims = {k: int(v) for k, v in zip(cols[1:7], rows[0][1:7])}
        return c


def verify_checksums(data_dir=None):
    """Compare every CSV against CHECKSUMS.txt. Returns list of (file, ok)."""
    data_dir = os.path.abspath(data_dir or DEFAULT_DATA)
    out = []
    with open(os.path.join(data_dir, "CHECKSUMS.txt")) as fh:
        for line in fh:
            if not line.strip():
                continue
            digest, name = line.split()
            h = hashlib.sha256()
            with open(os.path.join(data_dir, name), "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            out.append((name, h.hexdigest() == digest))
    return out
