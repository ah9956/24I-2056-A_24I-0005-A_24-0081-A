"""Module D: emergency queue.

alarms: list of (alarm_id, tick, priority), ticks never decrease.
At every tick the alarms that have arrived join the queue, then one alarm is
released: the most urgent one present (priority descending, tick ascending,
alarm_id ascending). An empty tick releases nothing.

Each strategy returns a list of (alarm_id, release_tick).

heap_release      primary: our binary heap, O(log m) per operation
sorted_release    baseline: sorted array, binary search for the slot then
                  list.insert (the shift is counted, it is O(m) per insert)
bucket_release    extra: ten FIFO buckets, one per priority. Valid because
                  inside one priority, arrival order is already tick then id.
"""
from ..heap import BinaryHeap
from ..ops import ensure


def _key(aid, tick, pr):
    return (-pr, tick, aid)


def _run(alarms, push, pop, size):
    out = []
    i = 0
    n = len(alarms)
    t = alarms[0][1] if alarms else 0
    while i < n or size():
        while i < n and alarms[i][1] <= t:
            push(alarms[i])
            i += 1
        if size():
            out.append((pop(), t))
            t += 1
        else:
            t = alarms[i][1]      # idle until the next alarm arrives
    return out


def heap_release(alarms, ops=None):
    ops = ensure(ops)
    h = BinaryHeap()
    res = _run(alarms,
               lambda a: h.push(_key(a[0], a[1], a[2])),
               lambda: h.pop()[2],
               lambda: len(h))
    ops.add("comparisons", h.cmp)
    ops.add("moves", h.moves)
    return res


def sorted_release(alarms, ops=None):
    """Kept sorted with the most urgent at the END, so a release is a pop()."""
    ops = ensure(ops)
    arr = []
    stats = [0, 0]   # comparisons, shifts

    def push(a):
        k = _key(a[0], a[1], a[2])
        # find slot so that arr stays in descending key order (urgent last)
        lo, hi = 0, len(arr)
        while lo < hi:
            stats[0] += 1
            mid = (lo + hi) >> 1
            if arr[mid] > k:
                lo = mid + 1
            else:
                hi = mid
        stats[1] += len(arr) - lo        # elements shifted right by insert
        arr.insert(lo, k)

    res = _run(alarms, push, lambda: arr.pop()[2], lambda: len(arr))
    ops.add("comparisons", stats[0])
    ops.add("shifts", stats[1])
    return res


def bucket_release(alarms, ops=None):
    ops = ensure(ops)
    buckets = [[] for _ in range(11)]
    heads = [0] * 11
    count = [0]
    scans = [0]

    def push(a):
        buckets[a[2]].append(a[0])
        count[0] += 1

    def pop():
        for p in range(10, 0, -1):
            scans[0] += 1
            if heads[p] < len(buckets[p]):
                heads[p] += 1
                count[0] -= 1
                return buckets[p][heads[p] - 1]
        raise RuntimeError("pop from empty bucket queue")

    res = _run(alarms, push, pop, lambda: count[0])
    ops.add("comparisons", scans[0])
    return res


def check_release(alarms, release):
    """Every alarm released once, never before arrival, one per tick, and the
    released alarm is the most urgent one present at that tick."""
    by = {a[0]: a for a in alarms}
    if sorted(r[0] for r in release) != sorted(by):
        return False, "not every alarm released exactly once"
    ticks = [r[1] for r in release]
    if len(set(ticks)) != len(ticks):
        return False, "two alarms released in one tick"
    for aid, t in release:
        if by[aid][1] > t:
            return False, f"alarm {aid} released before it arrived"
    # urgency check: sweep with a heap of present alarms (independent of the
    # implementation under test: it uses Python's sorted() as the reference)
    pending = []
    i = 0
    srt = sorted(alarms, key=lambda a: a[1])
    rel_set = set()
    for aid, t in release:
        while i < len(srt) and srt[i][1] <= t:
            pending.append(srt[i])
            i += 1
        present = [a for a in pending if a[0] not in rel_set]
        top = min(present, key=lambda a: _key(*a))
        if top[0] != aid:
            return False, f"tick {t}: released {aid} but {top[0]} was more urgent"
        rel_set.add(aid)
        if len(pending) > 4 * len(present) + 64:
            pending = present
    return True, "ok"


def wait_stats(alarms, release):
    by = {a[0]: a for a in alarms}
    waits = [t - by[aid][1] for aid, t in release]
    hi = [t - by[aid][1] for aid, t in release if by[aid][2] >= 9]
    return {
        "alarms": len(release),
        "mean_wait": sum(waits) / len(waits) if waits else 0.0,
        "max_wait": max(waits) if waits else 0,
        "mean_wait_p9plus": sum(hi) / len(hi) if hi else 0.0,
        "last_tick": release[-1][1] if release else 0,
    }
