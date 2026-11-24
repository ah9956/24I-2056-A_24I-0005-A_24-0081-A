"""Module I: nearest sites and checksums.

Closest pair (squared Euclidean distance, integers only)
    closest_pair_dc     primary, divide and conquer, O(n log n)
    closest_pair_brute  baseline, O(n^2)
Both return (d2, a, b) with a < b, the smallest such triple, so ties between
equally close pairs are broken by site ids and both always agree.

Long-number product
    karatsuba           primary, O(d^1.585) limb multiplications
    schoolbook          baseline, O(d^2)
Numbers are little-endian lists of base-10^4 limbs. The two numbers come
from the crate serials: A joins the 8-digit serials of the first half of the
crates (crate_id order), B joins the rest.
"""
from ..ops import ensure
from ..sorting import merge_sort

BASE = 10_000
DIGITS = 4


# ---------------- closest pair ----------------

def closest_pair_brute(pts, ops=None):
    """pts: list of (id, x, y)."""
    ops = ensure(ops)
    best = None
    n = len(pts)
    checks = 0
    for i in range(n):
        ia, xa, ya = pts[i]
        for j in range(i + 1, n):
            ib, xb, yb = pts[j]
            checks += 1
            d = (xa - xb) ** 2 + (ya - yb) ** 2
            t = (d, ia, ib) if ia < ib else (d, ib, ia)
            if best is None or t < best:
                best = t
    ops.add("distance_checks", checks)
    return best


def closest_pair_dc(pts, ops=None):
    ops = ensure(ops)
    if len(pts) < 2:
        raise ValueError("need two sites")
    px = merge_sort(pts, key=lambda p: (p[1], p[2], p[0]), ops=ops)
    checks = [0]

    def pair(a, b):
        d = (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2
        return (d, a[0], b[0]) if a[0] < b[0] else (d, b[0], a[0])

    def rec(lo, hi):
        """Returns (best triple, points of px[lo:hi] sorted by y)."""
        n = hi - lo
        if n <= 3:
            best = None
            for i in range(lo, hi):
                for j in range(i + 1, hi):
                    checks[0] += 1
                    t = pair(px[i], px[j])
                    if best is None or t < best:
                        best = t
            ys = sorted(px[lo:hi], key=lambda p: (p[2], p[1], p[0]))
            return best, ys
        mid = (lo + hi) // 2
        midx = px[mid][1]
        bl, yl = rec(lo, mid)
        br, yr = rec(mid, hi)
        best = bl if bl is not None and (br is None or bl < br) else br
        # merge by y
        ys = []
        i = j = 0
        while i < len(yl) and j < len(yr):
            if (yr[j][2], yr[j][1], yr[j][0]) < (yl[i][2], yl[i][1], yl[i][0]):
                ys.append(yr[j])
                j += 1
            else:
                ys.append(yl[i])
                i += 1
        ys.extend(yl[i:])
        ys.extend(yr[j:])
        d = best[0]
        strip = [p for p in ys if (p[1] - midx) ** 2 <= d]
        for a in range(len(strip)):
            pa = strip[a]
            for b in range(a + 1, len(strip)):
                pb = strip[b]
                if (pb[2] - pa[2]) ** 2 > best[0]:
                    break
                checks[0] += 1
                t = pair(pa, pb)
                if t < best:
                    best = t
        return best, ys

    best, _ = rec(0, len(px))
    ops.add("distance_checks", checks[0])
    return best


# ---------------- long numbers ----------------

def serial_numbers(crates):
    """crates: rows with serial in position 5. Returns the two decimal strings."""
    serials = [str(c[5]) for c in sorted(crates, key=lambda c: c[0])]
    h = (len(serials) + 1) // 2
    return "".join(serials[:h]), "".join(serials[h:])


def to_limbs(s):
    s = s.lstrip("0") or "0"
    out = []
    for end in range(len(s), 0, -DIGITS):
        out.append(int(s[max(0, end - DIGITS):end]))
    return out


def from_limbs(a):
    a = _trim(list(a))
    head = str(a[-1])
    return head + "".join(str(x).zfill(DIGITS) for x in reversed(a[:-1]))


def _trim(a):
    while len(a) > 1 and a[-1] == 0:
        a.pop()
    return a


def _carry(a):
    c = 0
    for i in range(len(a)):
        c += a[i]
        a[i] = c % BASE
        c //= BASE
    while c:
        a.append(c % BASE)
        c //= BASE
    return _trim(a)


def _add(a, b):
    if len(a) < len(b):
        a, b = b, a
    r = list(a)
    for i, x in enumerate(b):
        r[i] += x
    return r            # not normalised; carry later


def _sub(a, b):
    """a - b for unnormalised but non-negative results (used inside Karatsuba)."""
    r = list(a) + [0] * max(0, len(b) - len(a))
    for i, x in enumerate(b):
        r[i] -= x
    return r


def schoolbook(a, b, ops=None):
    ops = ensure(ops)
    r = [0] * (len(a) + len(b))
    for i, x in enumerate(a):
        if x == 0:
            continue
        for j, y in enumerate(b):
            r[i + j] += x * y
        # keep cells small so Python ints do not grow (still exact either way)
        if i % 64 == 63:
            _carry_inplace(r)
    ops.add("limb_mults", len(a) * len(b))
    return _carry(r)


def _carry_inplace(r):
    c = 0
    for k in range(len(r)):
        c += r[k]
        r[k] = c % BASE
        c //= BASE


def _school_raw(a, b, cnt):
    r = [0] * (len(a) + len(b))
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    cnt[0] += len(a) * len(b)
    return r


def karatsuba(a, b, ops=None, cutoff=32):
    ops = ensure(ops)
    cnt = [0]

    def rec(x, y):
        n = max(len(x), len(y))
        if n <= cutoff:
            return _school_raw(x, y, cnt)
        # pad to the same length so the split point is the same for both
        if len(x) < n:
            x = x + [0] * (n - len(x))
        if len(y) < n:
            y = y + [0] * (n - len(y))
        h = n // 2
        x0, x1 = x[:h], x[h:]
        y0, y1 = y[:h], y[h:]
        z0 = rec(x0, y0)
        z2 = rec(x1, y1)
        z1 = rec(_carry(_add(x0, x1)), _carry(_add(y0, y1)))
        mid = _sub(_sub(z1, z0), z2)
        r = [0] * (2 * n + 2)
        for i, v in enumerate(z0):
            r[i] += v
        for i, v in enumerate(mid):
            r[i + h] += v
        for i, v in enumerate(z2):
            r[i + 2 * h] += v
        return r

    res = _carry(rec(a, b))
    ops.add("limb_mults", cnt[0])
    return res


def multiply_strings(sa, sb, method="karatsuba", ops=None):
    a, b = to_limbs(sa), to_limbs(sb)
    r = karatsuba(a, b, ops) if method == "karatsuba" else schoolbook(a, b, ops)
    return from_limbs(r)
