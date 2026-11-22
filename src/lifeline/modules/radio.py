"""Module E: radio logs.

Phrase search (every start position, overlaps included)
    kmp_search      primary, O(n + m)
    naive_search    baseline, O(n m) worst case
    rabin_karp      second candidate, O(n + m) expected

Report comparison (Levenshtein distance with an edit script)
    edit_distance        primary, full DP table O(p q) time and memory
    edit_distance_2row   distance only, O(min(p, q)) memory
    edit_recursive       baseline, plain recursion with no memo, exponential

Compact transmission (prefix-free binary code of minimum total length)
    huffman_code    primary, our binary heap, O(n + k log k)
    fixed_code      baseline, ceil(log2 k) bits per symbol
"""
from ..heap import BinaryHeap
from ..ops import ensure


# ---------------- phrase search ----------------

def prefix_table(p, ops=None):
    m = len(p)
    pi = [0] * m
    k = 0
    cmp = 0
    for i in range(1, m):
        while k and p[i] != p[k]:
            cmp += 1
            k = pi[k - 1]
        cmp += 1
        if p[i] == p[k]:
            k += 1
        pi[i] = k
    if ops is not None:
        ops.add("pre_char_comparisons", cmp)
        ops.add("pre_table_entries", m)
    return pi


def kmp_search(text, p, ops=None):
    ops = ensure(ops)
    m = len(p)
    if m == 0:
        raise ValueError("empty pattern")
    pi = prefix_table(p, ops)
    out = []
    k = 0
    cmp = 0
    for i, ch in enumerate(text):
        while k and ch != p[k]:
            cmp += 1
            k = pi[k - 1]
        cmp += 1
        if ch == p[k]:
            k += 1
            if k == m:
                out.append(i - m + 1)
                k = pi[k - 1]
    ops.add("char_comparisons", cmp)
    return out


def naive_search(text, p, ops=None):
    ops = ensure(ops)
    n, m = len(text), len(p)
    out = []
    cmp = 0
    for s in range(n - m + 1):
        j = 0
        while j < m:
            cmp += 1
            if text[s + j] != p[j]:
                break
            j += 1
        if j == m:
            out.append(s)
    ops.add("char_comparisons", cmp)
    return out


def rabin_karp(text, p, ops=None, base=257, mod=(1 << 61) - 1):
    ops = ensure(ops)
    n, m = len(text), len(p)
    if m > n:
        return []
    hp = ht = 0
    for i in range(m):
        hp = (hp * base + ord(p[i])) % mod
        ht = (ht * base + ord(text[i])) % mod
    top = pow(base, m - 1, mod)
    out = []
    cmp = updates = false_hits = 0
    for s in range(n - m + 1):
        if hp == ht:
            # confirm character by character, a hash match is not proof
            j = 0
            while j < m and text[s + j] == p[j]:
                j += 1
            cmp += min(j + 1, m)
            if j == m:
                out.append(s)
            else:
                false_hits += 1
        if s < n - m:
            ht = ((ht - ord(text[s]) * top) * base + ord(text[s + m])) % mod
            updates += 1
    ops.add("char_comparisons", cmp)
    ops.add("hash_updates", updates)
    ops.add("false_hits", false_hits)
    return out


# ---------------- edit distance ----------------

def edit_distance(a, b, ops=None):
    """Returns (distance, script). script is a list of operations that turns a
    into b: ('keep', i, ch), ('sub', i, old, new), ('del', i, ch), ('ins', i, ch)
    where i is the position in a."""
    ops = ensure(ops)
    p, q = len(a), len(b)
    D = [[0] * (q + 1) for _ in range(p + 1)]
    for i in range(p + 1):
        D[i][0] = i
    for j in range(q + 1):
        D[0][j] = j
    for i in range(1, p + 1):
        ai = a[i - 1]
        row, prev = D[i], D[i - 1]
        for j in range(1, q + 1):
            c = prev[j - 1] + (ai != b[j - 1])
            d = prev[j] + 1
            if d < c:
                c = d
            d = row[j - 1] + 1
            if d < c:
                c = d
            row[j] = c
    ops.add("cells", p * q)
    script = []
    i, j = p, q
    while i > 0 or j > 0:
        if i > 0 and j > 0 and D[i][j] == D[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            if a[i - 1] == b[j - 1]:
                script.append(("keep", i - 1, a[i - 1]))
            else:
                script.append(("sub", i - 1, a[i - 1], b[j - 1]))
            i -= 1
            j -= 1
        elif i > 0 and D[i][j] == D[i - 1][j] + 1:
            script.append(("del", i - 1, a[i - 1]))
            i -= 1
        else:
            script.append(("ins", i, b[j - 1]))
            j -= 1
    script.reverse()
    return D[p][q], script


def apply_script(a, script):
    """Rebuild b from a and a script; used to check the script independently."""
    out = []
    for op in script:
        if op[0] == "keep":
            if a[op[1]] != op[2]:
                raise ValueError("keep does not match")
            out.append(op[2])
        elif op[0] == "sub":
            out.append(op[3])
        elif op[0] == "ins":
            out.append(op[2])
    return "".join(out)


def script_cost(script):
    return sum(1 for op in script if op[0] != "keep")


def edit_distance_2row(a, b, ops=None):
    if len(b) > len(a):
        a, b = b, a
    q = len(b)
    prev = list(range(q + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * q
        ai = a[i - 1]
        for j in range(1, q + 1):
            c = prev[j - 1] + (ai != b[j - 1])
            if prev[j] + 1 < c:
                c = prev[j] + 1
            if cur[j - 1] + 1 < c:
                c = cur[j - 1] + 1
            cur[j] = c
        prev = cur
    if ops is not None:
        ops.add("cells", len(a) * q)
    return prev[q]


def edit_recursive(a, b, ops=None):
    """Plain recursion, no memo. Exponential: only for tiny strings."""
    ops = ensure(ops)
    calls = [0]

    def go(i, j):
        calls[0] += 1
        if i == 0:
            return j
        if j == 0:
            return i
        if a[i - 1] == b[j - 1]:
            return go(i - 1, j - 1)
        return 1 + min(go(i - 1, j), go(i, j - 1), go(i - 1, j - 1))

    r = go(len(a), len(b))
    ops.add("calls", calls[0])
    return r


# ---------------- compression ----------------

def frequencies(text):
    f = {}
    for ch in text:
        f[ch] = f.get(ch, 0) + 1
    return f


def huffman_code(text, ops=None):
    """Returns (code dict symbol -> bit string, total bits).

    Ties are broken by (weight, smallest symbol in the subtree), so the code
    is the same on every run. One distinct symbol gets the code '0'.
    """
    ops = ensure(ops)
    freq = frequencies(text)
    if not freq:
        return {}, 0
    if len(freq) == 1:
        (s, f), = freq.items()
        return {s: "0"}, f
    h = BinaryHeap()
    # node: (weight, min_symbol, id, left, right, symbol)
    nodes = []
    for s in sorted(freq):
        nodes.append((None, None, s))
        h.push((freq[s], s, len(nodes) - 1))
    while len(h) > 1:
        w1, s1, a = h.pop()
        w2, s2, b = h.pop()
        nodes.append((a, b, None))
        h.push((w1 + w2, min(s1, s2), len(nodes) - 1))
    root = h.pop()[2]
    code = {}
    st = [(root, "")]
    while st:
        i, pre = st.pop()
        l, r, s = nodes[i]
        if s is not None:
            code[s] = pre
        else:
            st.append((l, pre + "0"))
            st.append((r, pre + "1"))
    ops.add("queue_ops", h.cmp + h.moves)
    total = sum(freq[s] * len(code[s]) for s in freq)
    return code, total


def fixed_code(text, ops=None):
    freq = frequencies(text)
    k = len(freq)
    bits = max(1, (k - 1).bit_length())
    code = {s: format(i, f"0{bits}b") for i, s in enumerate(sorted(freq))}
    return code, bits * len(text)


def is_prefix_free(code):
    words = sorted(code.values())
    return all(not b.startswith(a) for a, b in zip(words, words[1:]))


def encode(text, code):
    return "".join(code[c] for c in text)


def decode(bits, code):
    inv = {v: k for k, v in code.items()}
    out = []
    cur = ""
    for b in bits:
        cur += b
        if cur in inv:
            out.append(inv[cur])
            cur = ""
    if cur:
        raise ValueError("bits left over after decoding")
    return "".join(out)
