"""Module G: chains and cuts.

Matrix chain (dims d0..dn, matrix i is d[i-1] x d[i])
    matrix_chain_dp     primary, O(n^3) time, O(n^2) memory, with bracketing
    left_to_right       baseline, ((A1 A2) A3)..., O(n)
    chain_brute         reference, tries every bracketing (Catalan many)

Drum cutting (price[j] for j = 1..L)
    rod_cut_dp          primary, O(L^2), returns the piece lengths
    rod_cut_greedy      baseline: keep cutting the piece with the best
                        price per length that still fits
    rod_cut_brute       reference, every composition of L (2^(L-1))
"""
from fractions import Fraction as _F  # only used inside the greedy key
from ..ops import ensure


def matrix_chain_dp(d, ops=None):
    ops = ensure(ops)
    n = len(d) - 1
    if n < 1:
        raise ValueError("need at least one matrix")
    INF = float("inf")
    m = [[0] * (n + 1) for _ in range(n + 1)]
    s = [[0] * (n + 1) for _ in range(n + 1)]
    cells = 0
    for length in range(2, n + 1):
        for i in range(1, n - length + 2):
            j = i + length - 1
            best = INF
            arg = i
            di = d[i - 1]
            dj = d[j]
            mi = m[i]
            for k in range(i, j):
                c = mi[k] + m[k + 1][j] + di * d[k] * dj
                if c < best:
                    best = c
                    arg = k
            cells += j - i
            m[i][j] = best
            s[i][j] = arg
    ops.add("cells", cells)

    def paren(i, j):
        if i == j:
            return f"A{i}"
        k = s[i][j]
        return "(" + paren(i, k) + " " + paren(k + 1, j) + ")"

    # iterative rebuild would be longer; recursion depth is at most n <= 300
    import sys
    if n + 50 > sys.getrecursionlimit():
        sys.setrecursionlimit(n + 1000)
    return m[1][n], paren(1, n)


def left_to_right(d, ops=None):
    n = len(d) - 1
    cost = 0
    for k in range(2, n + 1):
        cost += d[0] * d[k - 1] * d[k]
    if ops is not None:
        ops.add("cells", n)
    br = "A1"
    for k in range(2, n + 1):
        br = f"({br} A{k})"
    return cost, br


def chain_brute(d, ops=None):
    ops = ensure(ops)
    calls = [0]

    def go(i, j):
        calls[0] += 1
        if i == j:
            return 0
        return min(go(i, k) + go(k + 1, j) + d[i - 1] * d[k] * d[j] for k in range(i, j))

    r = go(1, len(d) - 1)
    ops.add("calls", calls[0])
    return r


def bracket_cost(d, br):
    """Evaluate a bracketing string, independent check of the DP answer."""
    tokens = br.replace("(", " ( ").replace(")", " ) ").split()
    st = []
    cost = 0
    for t in tokens:
        if t == "(":
            st.append(t)
        elif t == ")":
            b = st.pop()
            a = st.pop()
            st.pop()
            if a[1] != b[0]:
                raise ValueError("dimensions do not match")
            cost += a[0] * a[1] * b[1]
            st.append((a[0], b[1]))
        else:
            i = int(t[1:])
            st.append((d[i - 1], d[i]))
    return cost


def rod_cut_dp(price, ops=None):
    """price[0] unused, price[j] for a piece of length j. Returns (value, pieces)."""
    ops = ensure(ops)
    L = len(price) - 1
    best = [0] * (L + 1)
    first = [0] * (L + 1)
    for n in range(1, L + 1):
        b = -1
        arg = 0
        for j in range(1, n + 1):
            v = price[j] + best[n - j]
            if v > b:
                b = v
                arg = j
        best[n] = b
        first[n] = arg
    ops.add("cells", L * (L + 1) // 2)
    pieces = []
    n = L
    while n > 0:
        pieces.append(first[n])
        n -= first[n]
    return best[L], sorted(pieces, reverse=True)


def rod_cut_greedy(price, ops=None):
    L = len(price) - 1
    # best density first, ties by longer piece
    order = sorted(range(1, L + 1), key=lambda j: (-_F(price[j], j), -j))
    left = L
    pieces = []
    for j in order:
        while j <= left:
            pieces.append(j)
            left -= j
        if left == 0:
            break
    if ops is not None:
        ops.add("cells", L)
    return sum(price[j] for j in pieces), sorted(pieces, reverse=True)


def rod_cut_brute(price, ops=None):
    ops = ensure(ops)
    L = len(price) - 1
    best = 0
    count = 0
    # each of the L-1 gaps is cut or not
    for mask in range(1 << (L - 1)):
        count += 1
        v = 0
        run = 1
        for g in range(L - 1):
            if mask >> g & 1:
                v += price[run]
                run = 1
            else:
                run += 1
        v += price[run]
        if v > best:
            best = v
    ops.add("subsets", count)
    return best
