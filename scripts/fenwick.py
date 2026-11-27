#!/usr/bin/env python3
"""Fenwick (binary indexed) trees: prefix sums with point updates, and a
range-update variant.

`Fenwick` keeps running sums over a list so that `add(i, d)`, `prefix(i)` and
`range_sum(l, r)` each take O(log n), and `lower_bound(target)` finds the first
index whose prefix sum reaches `target` (for non-negative data) in O(log n).
`RangeFenwick` supports `range_add(l, r, d)` and `range_sum(l, r)` together by
keeping two trees. Indices are 0-based and ranges are inclusive on both ends.

The CLI reads a script: the first line is the initial values, then one command
per line (`add I D`, `prefix I`, `sum L R`, `find T`, `set I V`). Blank lines
and `#` comments are skipped. Pure stdlib."""

import argparse
import sys


class Fenwick:
    def __init__(self, values=()):
        values = list(values)
        self.n = len(values)
        # The tree is 1-based internally. Building by pushing each node's total
        # to its parent is O(n) instead of n separate O(log n) adds.
        self._tree = [0] + values
        for i in range(1, self.n + 1):
            j = i + (i & -i)
            if j <= self.n:
                self._tree[j] += self._tree[i]

    def __len__(self):
        return self.n

    def _check(self, i):
        if not isinstance(i, int) or isinstance(i, bool):
            raise TypeError(f"index must be an int, got {i!r}")
        if not 0 <= i < self.n:
            raise IndexError(f"index {i} out of range for size {self.n}")

    def add(self, i, delta):
        """Add `delta` to the value at index `i`."""
        self._check(i)
        i += 1
        while i <= self.n:
            self._tree[i] += delta
            i += i & -i

    def prefix(self, i):
        """Sum of values[0..i] inclusive. `prefix(-1)` is 0."""
        if i == -1:
            return 0
        self._check(i)
        i += 1
        total = 0
        while i > 0:
            total += self._tree[i]
            i -= i & -i
        return total

    def range_sum(self, left, right):
        """Sum of values[left..right] inclusive; 0 when the range is empty."""
        if left > right:
            return 0
        self._check(left)
        self._check(right)
        return self.prefix(right) - self.prefix(left - 1)

    def get(self, i):
        return self.range_sum(i, i)

    def set(self, i, value):
        self.add(i, value - self.get(i))

    def total(self):
        return self.prefix(self.n - 1) if self.n else 0

    def lower_bound(self, target):
        """Smallest index whose prefix sum is >= target, or `n` if there is none.

        Only meaningful when every value is >= 0, so prefix sums never decrease.
        A target <= 0 gives 0."""
        if target <= 0:
            return 0
        pos = 0
        step = 1
        while step * 2 <= self.n:
            step *= 2
        while step:
            nxt = pos + step
            if nxt <= self.n and self._tree[nxt] < target:
                pos = nxt
                target -= self._tree[nxt]
            step //= 2
        return pos  # 0-based index of the first element that reaches the target

    def to_list(self):
        return [self.get(i) for i in range(self.n)]


class RangeFenwick:
    """Range add and range sum, using two Fenwick trees.

    With d[i] = a[i] - a[i-1], the prefix sum of a up to p is
    (p + 1) * sum(d[0..p]) - sum(i * d[i] for i in 0..p), so tracking d and
    i * d[i] in two trees is enough."""

    def __init__(self, values=()):
        values = list(values)
        self.n = len(values)
        diffs = [v - (values[i - 1] if i else 0) for i, v in enumerate(values)]
        self._d = Fenwick(diffs)
        self._id = Fenwick([i * d for i, d in enumerate(diffs)])

    def __len__(self):
        return self.n

    def _point(self, i, delta):
        if i < self.n:  # an update ending at the last element has no "i+1" to cancel
            self._d.add(i, delta)
            self._id.add(i, i * delta)

    def range_add(self, left, right, delta):
        """Add `delta` to every value in [left, right]."""
        if left > right:
            return
        self._d._check(left)
        self._d._check(right)
        self._point(left, delta)
        self._point(right + 1, -delta)

    def prefix(self, i):
        if i == -1:
            return 0
        self._d._check(i)
        return (i + 1) * self._d.prefix(i) - self._id.prefix(i)

    def range_sum(self, left, right):
        if left > right:
            return 0
        self._d._check(left)
        self._d._check(right)
        return self.prefix(right) - self.prefix(left - 1)

    def get(self, i):
        return self.range_sum(i, i)


class ScriptError(Exception):
    pass


def run_script(text):
    """Run a script and return the list of output lines."""
    lines = [(n, ln.strip()) for n, ln in enumerate(text.splitlines(), 1)]
    lines = [(n, ln) for n, ln in lines if ln and not ln.startswith("#")]
    if not lines:
        raise ScriptError("empty script: the first line must be the initial values")
    first_no, first = lines[0]
    try:
        tree = Fenwick(int(tok) for tok in first.split())
    except ValueError:
        raise ScriptError(f"line {first_no}: initial values must be integers") from None
    out = []
    arity = {"add": 2, "set": 2, "prefix": 1, "sum": 2, "find": 1}
    for no, line in lines[1:]:
        parts = line.split()
        cmd, args = parts[0], parts[1:]
        if cmd not in arity:
            raise ScriptError(f"line {no}: unknown command {cmd!r}")
        if len(args) != arity[cmd]:
            raise ScriptError(f"line {no}: {cmd} takes {arity[cmd]} argument(s)")
        try:
            nums = [int(a) for a in args]
        except ValueError:
            raise ScriptError(f"line {no}: arguments must be integers") from None
        try:
            if cmd == "add":
                tree.add(*nums)
            elif cmd == "set":
                tree.set(*nums)
            elif cmd == "prefix":
                out.append(str(tree.prefix(nums[0])))
            elif cmd == "sum":
                out.append(str(tree.range_sum(*nums)))
            else:
                out.append(str(tree.lower_bound(nums[0])))
        except IndexError as err:
            raise ScriptError(f"line {no}: {err}") from None
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="fenwick.py",
        description="Run a script of Fenwick-tree commands (first line: initial values).",
        epilog="Exit 0 on success, 1 for a script or file error, 2 for a usage error.",
    )
    ap.add_argument("file", nargs="?", help="script file (default: stdin)")
    args = ap.parse_args(argv)
    try:
        if args.file in (None, "-"):
            text = sys.stdin.read()
        else:
            with open(args.file, encoding="utf-8") as f:
                text = f.read()
        lines = run_script(text)
    except OSError as err:
        print(f"fenwick: {err.strerror or err}", file=sys.stderr)
        return 1
    except ScriptError as err:
        print(f"fenwick: {err}", file=sys.stderr)
        return 1
    for ln in lines:
        print(ln)
    return 0


if __name__ == "__main__":
    sys.exit(main())
