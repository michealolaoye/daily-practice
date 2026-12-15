#!/usr/bin/env python3
"""Minimum-cost assignment (the Hungarian algorithm, O(n^2 m))."""

import sys
from fractions import Fraction
from numbers import Rational


def _check(cost):
    rows = [list(r) for r in cost]
    if not rows:
        return rows, 0
    width = len(rows[0])
    for r in rows:
        if len(r) != width:
            raise ValueError("rows must all have the same length")
        for v in r:
            if isinstance(v, bool) or not isinstance(v, Rational):
                raise TypeError("costs must be integers or Fractions")
    if len(rows) > width:
        raise ValueError("more rows than columns; transpose the matrix")
    return rows, width


def assign(cost, maximize=False):
    """Give each row its own column at least total cost.

    Returns (total, columns) where columns[i] is the column of row i. A matrix
    with more columns than rows leaves some columns unused. Costs are exact.
    """
    rows, m = _check(cost)
    n = len(rows)
    if n == 0:
        return 0, []
    sign = -1 if maximize else 1
    a = [[sign * v for v in r] for r in rows]
    zero = a[0][0] * 0
    inf = None  # "infinite" is tracked with a flag so exact numbers never overflow

    u = [zero] * (n + 1)
    v = [zero] * (m + 1)
    owner = [0] * (m + 1)  # owner[j] = row (1-based) matched to column j, 0 if free
    way = [0] * (m + 1)

    for i in range(1, n + 1):
        owner[0] = i
        j0 = 0
        minv = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = owner[j0]
            delta, j1 = inf, 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                if minv[j] is inf or cur < minv[j]:
                    minv[j] = cur
                    way[j] = j0
                if delta is inf or minv[j] < delta:
                    delta, j1 = minv[j], j
            for j in range(m + 1):
                if used[j]:
                    u[owner[j]] += delta
                    v[j] -= delta
                elif minv[j] is not inf:
                    minv[j] -= delta
            j0 = j1
            if owner[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            owner[j0] = owner[j1]
            j0 = j1

    columns = [0] * n
    for j in range(1, m + 1):
        if owner[j]:
            columns[owner[j] - 1] = j - 1
    total = sum(rows[i][columns[i]] for i in range(n))
    return total, columns


def parse_matrix(text):
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split("#", 1)[0].split()
        if not fields:
            continue
        try:
            rows.append([Fraction(f) for f in fields])
        except (ValueError, ZeroDivisionError):
            raise ValueError(f"line {number}: not a number") from None
    return rows


def main(argv):
    maximize = "--max" in argv
    args = [a for a in argv if a != "--max"]
    if len(args) != 1:
        print("usage: hungarian.py [--max] FILE  ('-' reads stdin)", file=sys.stderr)
        return 2
    try:
        if args[0] == "-":
            text = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            with open(args[0], encoding="utf-8-sig") as handle:
                text = handle.read()
        cost = parse_matrix(text)
        total, columns = assign(cost, maximize)
    except (OSError, ValueError, TypeError) as error:
        print(f"hungarian: {error}", file=sys.stderr)
        return 2
    print(f"total: {total}")
    for i, j in enumerate(columns):
        print(f"row {i + 1} -> column {j + 1}  ({cost[i][j]})")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
