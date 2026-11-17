"""Sorting routines used by the modules.

merge_sort is the one the modules use: O(n log n) on every input and stable,
so the dock-order trap (case 46, input already sorted) cannot hurt it.
quicksort_first_pivot is kept only as the naive comparison for that trap: on
sorted input every partition is lopsided and it degrades to O(n^2).
"""
import sys


def merge_sort(items, key, ops=None):
    """Return a new list sorted by key(item) ascending. Stable."""
    keys = [(key(x), i) for i, x in enumerate(items)]
    n = len(keys)
    cmp = 0
    moves = 0
    src = keys
    dst = [None] * n
    width = 1
    # bottom-up merge sort, no recursion so no depth limit for big inputs
    while width < n:
        for lo in range(0, n, 2 * width):
            mid = min(lo + width, n)
            hi = min(lo + 2 * width, n)
            i, j, k = lo, mid, lo
            while i < mid and j < hi:
                cmp += 1
                if src[j][0] < src[i][0]:
                    dst[k] = src[j]
                    j += 1
                else:
                    dst[k] = src[i]
                    i += 1
                k += 1
            while i < mid:
                dst[k] = src[i]
                i += 1
                k += 1
            while j < hi:
                dst[k] = src[j]
                j += 1
                k += 1
            moves += hi - lo
        src, dst = dst, src
        width *= 2
    if ops is not None:
        ops.add("key_comparisons", cmp)
        ops.add("element_moves", moves)
    return [items[i] for _, i in src]


def quicksort_first_pivot(items, key, ops=None):
    """Textbook quicksort with the first element as pivot (Lomuto style).

    Only here to show the dock-order trap. Iterative with an explicit stack so
    a sorted input of a few thousand items does not hit the recursion limit.
    """
    arr = [(key(x), i) for i, x in enumerate(items)]
    cmp = 0
    moves = 0
    stack = [(0, len(arr) - 1)]
    max_depth = 0
    while stack:
        max_depth = max(max_depth, len(stack))
        lo, hi = stack.pop()
        if lo >= hi:
            continue
        pivot = arr[lo]
        i = lo
        for j in range(lo + 1, hi + 1):
            cmp += 1
            if arr[j] < pivot:
                i += 1
                arr[i], arr[j] = arr[j], arr[i]
                moves += 2
        arr[lo], arr[i] = arr[i], arr[lo]
        moves += 2
        stack.append((lo, i - 1))
        stack.append((i + 1, hi))
    if ops is not None:
        ops.add("key_comparisons", cmp)
        ops.add("element_moves", moves)
        ops.add("max_stack", max_depth)
    return [items[i] for _, i in arr]
