"""Module A: relief inventory (0/1 knapsack).

crates: list of (crate_id, weight, value). capacity W >= 0.
Every function returns (total_value, total_weight, sorted list of crate_ids).

knapsack_dp       primary, O(nW) time. Keeps one bit row per item to rebuild
                  the chosen set, so memory is n*(W+1) bytes.
greedy_ratio      baseline, O(n log n). Ratio compared as an exact fraction.
brute_force       reference for small n, O(2^n), checks every subset.
"""
from ..ops import ensure
from ..sorting import merge_sort


class Fraction:
    """value/weight compared by cross multiplication, never as a float."""
    __slots__ = ("v", "w")

    def __init__(self, v, w):
        self.v = v
        self.w = w

    def __lt__(self, other):
        return self.v * other.w < other.v * self.w

    def __eq__(self, other):
        return self.v * other.w == other.v * self.w


class RatioKey:
    """Sort key for 'ratio' order: ratio descending, then crate_id ascending."""
    __slots__ = ("f", "cid")

    def __init__(self, v, w, cid):
        self.f = Fraction(v, w)
        self.cid = cid

    def __lt__(self, other):
        if self.f == other.f:
            return self.cid < other.cid
        return other.f < self.f


def knapsack_dp(crates, W, ops=None):
    ops = ensure(ops)
    if W < 0:
        raise ValueError("capacity must be non-negative")
    n = len(crates)
    best = [0] * (W + 1)
    keep = []
    cells = 0
    for cid, w, v in crates:
        if w > W:
            keep.append(None)
            continue
        # new[c] = max(best[c], best[c-w] + v) for c >= w, using the old row
        old_tail = best[w:]
        cand = [x + v for x in best[: W + 1 - w]]
        take = bytearray(W + 1)
        new_tail = []
        app = new_tail.append
        for c, (a, b) in enumerate(zip(old_tail, cand)):
            if b > a:
                app(b)
                take[c + w] = 1
            else:
                app(a)
        best[w:] = new_tail
        keep.append(take)
        cells += W + 1 - w
    ops.add("cells", cells)
    ops.add("items_examined", n)
    # walk back from the last item to rebuild the set
    c = W
    chosen = []
    for i in range(n - 1, -1, -1):
        row = keep[i]
        if row is not None and row[c]:
            cid, w, v = crates[i]
            chosen.append(cid)
            c -= w
    chosen.sort()
    by_id = {cid: (w, v) for cid, w, v in crates}
    tw = sum(by_id[c][0] for c in chosen)
    tv = sum(by_id[c][1] for c in chosen)
    assert tv == best[W]
    return tv, tw, chosen


def knapsack_value_only(crates, W, ops=None):
    """Same DP with one row and no rebuild. O(W) memory, used for experiments."""
    best = [0] * (W + 1)
    cells = 0
    for cid, w, v in crates:
        if w > W:
            continue
        cand = [x + v for x in best[: W + 1 - w]]
        best[w:] = [b if b > a else a for a, b in zip(best[w:], cand)]
        cells += W + 1 - w
    if ops is not None:
        ops.add("cells", cells)
    return best[W]


def greedy_ratio(crates, W, ops=None):
    ops = ensure(ops)
    order = merge_sort(crates, key=lambda c: RatioKey(c[2], c[1], c[0]), ops=ops)
    left = W
    chosen = []
    tv = 0
    for cid, w, v in order:
        ops.add("items_examined")
        if w <= left:
            chosen.append(cid)
            left -= w
            tv += v
    chosen.sort()
    return tv, W - left, chosen


def brute_force(crates, W, ops=None, limit=30):
    """Every subset, by depth-first enumeration. Refuses n > limit."""
    ops = ensure(ops)
    n = len(crates)
    if n > limit:
        raise ValueError(f"brute force refused for n={n} > {limit}")
    ws = [c[1] for c in crates]
    vs = [c[2] for c in crates]
    best_v = -1
    best_mask = 0
    count = 0
    # iterative Gray-code walk: each step flips one item, O(1) update per subset
    tw = tv = 0
    mask = 0
    for k in range(1 << n):
        if k:
            bit = (k & -k).bit_length() - 1
            mask ^= 1 << bit
            if mask >> bit & 1:
                tw += ws[bit]
                tv += vs[bit]
            else:
                tw -= ws[bit]
                tv -= vs[bit]
        count += 1
        if tw <= W and tv > best_v:
            best_v = tv
            best_mask = mask
    ops.add("subsets", count)
    chosen = sorted(crates[i][0] for i in range(n) if best_mask >> i & 1)
    tw = sum(crates[i][1] for i in range(n) if best_mask >> i & 1)
    return best_v, tw, chosen


def day_values(case_crates, multipliers):
    """Apply the campaign's value multipliers: floor(base * mult) per category.

    multipliers maps cat -> (num, den) so 1.5 never turns into a float.
    Returns list of (crate_id, weight, value).
    """
    out = []
    for cid, cat, w, v, exp, serial in case_crates:
        num, den = multipliers.get(cat, (1, 1))
        out.append((cid, w, v * num // den))
    return out


def check_load(crates, W, chosen):
    """Invariant check used by tests and the campaign."""
    by_id = {c[0]: c for c in crates}
    if len(set(chosen)) != len(chosen):
        return False, "a crate is loaded twice"
    if any(c not in by_id for c in chosen):
        return False, "unknown crate"
    tw = sum(by_id[c][1] for c in chosen)
    if tw > W:
        return False, f"load {tw} kg exceeds capacity {W}"
    return True, "ok"
