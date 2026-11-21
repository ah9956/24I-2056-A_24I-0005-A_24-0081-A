"""Module C: rescue scheduling (interval scheduling).

windows: list of (window_id, start, finish, value). Two windows are
compatible when one finishes no later than the other starts (touching is OK).

max_count_greedy   most windows. Earliest finish first, exact, O(n log n)
max_value_dp       most total value. Weighted interval DP with binary
                   search for the last compatible window, O(n log n)
value_greedy_eft   baseline for value: earliest-finish greedy, ignores value
brute_force        reference for small n: DFS over compatible subsets
"""
from ..ops import ensure
from ..sorting import merge_sort


def _by_finish(windows, ops):
    # 'finish' order: finish ascending, ties by window_id
    return merge_sort(windows, key=lambda w: (w[2], w[0]), ops=ops)


def max_count_greedy(windows, ops=None):
    ops = ensure(ops)
    order = _by_finish(windows, ops)
    chosen = []
    last = -1
    for wid, s, f, v in order:
        ops.add("items_examined")
        if s >= last:
            chosen.append(wid)
            last = f
    return len(chosen), sorted(chosen)


def value_greedy_eft(windows, ops=None):
    """The same greedy, scored by value. Fast but not optimal for value."""
    ops = ensure(ops)
    n, chosen = max_count_greedy(windows, ops)
    val = {w[0]: w[3] for w in windows}
    return sum(val[c] for c in chosen), chosen


def max_value_dp(windows, ops=None):
    ops = ensure(ops)
    order = _by_finish(windows, ops)
    n = len(order)
    finishes = [w[2] for w in order]
    # p[j] = number of windows (in finish order) that end by start of window j
    p = [0] * n
    probes = 0
    for j in range(n):
        s = order[j][1]
        lo, hi = 0, j          # search in finishes[0:j]
        while lo < hi:
            probes += 1
            mid = (lo + hi) >> 1
            if finishes[mid] <= s:
                lo = mid + 1
            else:
                hi = mid
        p[j] = lo
    best = [0] * (n + 1)
    for j in range(1, n + 1):
        take = order[j - 1][3] + best[p[j - 1]]
        best[j] = take if take > best[j - 1] else best[j - 1]
    ops.add("cells", n)
    ops.add("binary_search_probes", probes)
    chosen = []
    j = n
    while j > 0:
        take = order[j - 1][3] + best[p[j - 1]]
        if take > best[j - 1]:
            chosen.append(order[j - 1][0])
            j = p[j - 1]
        else:
            j -= 1
    return best[n], sorted(chosen)


def brute_force(windows, ops=None, limit=24):
    """Exact (count, value) optima by DFS over compatible subsets."""
    ops = ensure(ops)
    if len(windows) > limit:
        raise ValueError("brute force refused: too many windows")
    order = sorted(windows, key=lambda w: (w[2], w[0]))
    n = len(order)
    best_c = 0
    best_v = 0
    calls = 0
    stack = [(0, -1, 0, 0)]   # next index, last finish, count, value
    while stack:
        i, last, c, v = stack.pop()
        calls += 1
        if c > best_c:
            best_c = c
        if v > best_v:
            best_v = v
        for k in range(i, n):
            if order[k][1] >= last:
                stack.append((k + 1, order[k][2], c + 1, v + order[k][3]))
    ops.add("subsets", calls)
    return best_c, best_v


def check_compatible(windows, chosen):
    by = {w[0]: w for w in windows}
    sel = sorted((by[c] for c in chosen), key=lambda w: (w[1], w[2]))
    for a, b in zip(sel, sel[1:]):
        if a[2] > b[1]:
            return False, f"windows {a[0]} and {b[0]} overlap"
    return True, "ok"
