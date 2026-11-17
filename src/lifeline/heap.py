"""A binary min-heap written from scratch.

Items are compared with < only, so callers pass tuples whose order is the
total order they want (for example (-priority, tick, alarm_id)).
comparisons and moves are counted as in Section 7.3 (a swap is 2 moves).
"""


class BinaryHeap:
    __slots__ = ("a", "cmp", "moves")

    def __init__(self):
        self.a = []
        self.cmp = 0
        self.moves = 0

    def __len__(self):
        return len(self.a)

    def push(self, item):
        a = self.a
        a.append(item)
        i = len(a) - 1
        cmp = 0
        moves = 1
        # sift up: move the hole up instead of swapping every level
        while i > 0:
            p = (i - 1) >> 1
            cmp += 1
            if item < a[p]:
                a[i] = a[p]
                moves += 1
                i = p
            else:
                break
        a[i] = item
        self.cmp += cmp
        self.moves += moves

    def peek(self):
        return self.a[0]

    def pop(self):
        a = self.a
        last = a.pop()
        if not a:
            self.moves += 1
            return last
        top = a[0]
        n = len(a)
        i = 0
        cmp = 0
        moves = 1
        while True:
            l = 2 * i + 1
            if l >= n:
                break
            r = l + 1
            c = l
            if r < n:
                cmp += 1
                if a[r] < a[l]:
                    c = r
            cmp += 1
            if a[c] < last:
                a[i] = a[c]
                moves += 1
                i = c
            else:
                break
        a[i] = last
        self.cmp += cmp
        self.moves += moves
        return top
