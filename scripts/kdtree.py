#!/usr/bin/env python3
"""k-d tree for nearest-neighbour, radius and box queries on points in k dimensions.

`KDTree(points)` splits the points at the median along one axis at a time
(cycling through the axes), which keeps the tree balanced. Queries skip whole
subtrees whenever the splitting plane is farther away than the best answer so
far, so a nearest-neighbour lookup is about O(log n) on well-spread data
(and still correct, just slower, on awkward data).

  nearest(q)            (point, distance) closest to q
  k_nearest(q, k)       the k closest, nearest first
  within_radius(q, r)   every point at distance <= r, nearest first
  in_box(lo, hi)        every point with lo[i] <= p[i] <= hi[i] for all i
  insert(point)         add a point (the tree can become unbalanced)

Points are tuples of ints or floats, all the same length. Distances are
Euclidean. Duplicate points are kept. The CLI reads points from a CSV-like
file. Pure stdlib."""

import argparse
import heapq
import math
import sys


def _check_point(p, dims=None):
    if isinstance(p, (str, bytes)) or not hasattr(p, "__len__"):
        raise TypeError(f"a point must be a sequence of numbers, got {p!r}")
    p = tuple(p)
    if not p:
        raise ValueError("a point needs at least one coordinate")
    for c in p:
        if isinstance(c, bool) or not isinstance(c, (int, float)):
            raise TypeError(f"coordinates must be numbers, got {c!r}")
        if isinstance(c, float) and not math.isfinite(c):
            raise ValueError(f"coordinates must be finite, got {c!r}")
    if dims is not None and len(p) != dims:
        raise ValueError(f"expected {dims} coordinates, got {len(p)}")
    return p


def _dist2(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


class _Node:
    __slots__ = ("point", "axis", "left", "right")

    def __init__(self, point, axis):
        self.point = point
        self.axis = axis
        self.left = None
        self.right = None


class KDTree:
    def __init__(self, points=()):
        pts = list(points)
        self.dims = None
        if pts:
            self.dims = len(_check_point(pts[0]))
            pts = [_check_point(p, self.dims) for p in pts]
        self._size = len(pts)
        self._root = self._build(pts, 0)

    def __len__(self):
        return self._size

    def _build(self, pts, depth):
        if not pts:
            return None
        axis = depth % self.dims
        pts.sort(key=lambda p: p[axis])
        mid = len(pts) // 2
        # Points equal to the median on this axis may sit on both sides; queries
        # treat "equal" as possibly-left-or-right, so that's fine. Put the median
        # first among equals so the left side holds only strictly smaller values.
        while mid > 0 and pts[mid - 1][axis] == pts[mid][axis]:
            mid -= 1
        node = _Node(pts[mid], axis)
        node.left = self._build(pts[:mid], depth + 1)
        node.right = self._build(pts[mid + 1 :], depth + 1)
        return node

    def insert(self, point):
        point = _check_point(point, self.dims)
        if self.dims is None:
            self.dims = len(point)
        if self._root is None:
            self._root = _Node(point, 0)
        else:
            node = self._root
            while True:
                side = "left" if point[node.axis] < node.point[node.axis] else "right"
                child = getattr(node, side)
                if child is None:
                    setattr(node, side, _Node(point, (node.axis + 1) % self.dims))
                    break
                node = child
        self._size += 1

    def height(self):
        """Number of levels (0 for an empty tree)."""
        deepest, stack = 0, [(self._root, 1)]
        while stack:
            node, depth = stack.pop()
            if node is not None:
                deepest = max(deepest, depth)
                stack.extend(((node.left, depth + 1), (node.right, depth + 1)))
        return deepest

    def points(self):
        """All points, in no particular order."""
        out, stack = [], [self._root]
        while stack:
            n = stack.pop()
            if n is not None:
                out.append(n.point)
                stack.extend((n.left, n.right))
        return out

    def _query_point(self, q):
        if self.dims is None:
            raise ValueError("the tree is empty")
        return _check_point(q, self.dims)

    def k_nearest(self, query, k):
        """The `k` closest points as (point, distance), nearest first (ties broken by point)."""
        q = self._query_point(query) if self._root is not None else _check_point(query)
        if not isinstance(k, int) or isinstance(k, bool) or k < 0:
            raise ValueError("k must be a non-negative integer")
        if k == 0 or self._root is None:
            return []
        heap = []  # max-heap by distance, as (-dist2, counter, point)
        counter = 0
        stack = [(self._root, 0.0)]  # (node, lower bound on squared distance to its region)
        while stack:
            node, bound = stack.pop()
            if len(heap) == k and bound > -heap[0][0]:
                continue
            d2 = _dist2(q, node.point)
            counter += 1
            if len(heap) < k:
                heapq.heappush(heap, (-d2, counter, node.point))
            elif d2 < -heap[0][0]:
                heapq.heapreplace(heap, (-d2, counter, node.point))
            diff = q[node.axis] - node.point[node.axis]
            near, far = (node.left, node.right) if diff < 0 else (node.right, node.left)
            # Visit the far side later (it is popped last because it is pushed first).
            # Points equal to the splitting value can be on either side, so the far
            # side's bound is the plane distance and nothing more.
            if far is not None:
                stack.append((far, diff * diff))
            if near is not None:
                stack.append((near, bound))
        result = sorted(((-nd2, p) for nd2, _, p in heap))
        return [(p, math.sqrt(d2)) for d2, p in result]

    def nearest(self, query):
        """(point, distance) of the closest point. Raises ValueError on an empty tree."""
        found = self.k_nearest(query, 1) if self._root is not None else []
        if not found:
            raise ValueError("the tree is empty")
        return found[0]

    def within_radius(self, query, radius):
        """Every point at distance <= radius, as (point, distance), nearest first."""
        if isinstance(radius, bool) or not isinstance(radius, (int, float)) or radius < 0 or math.isnan(radius):
            raise ValueError("radius must be a non-negative number")
        if self._root is None:
            _check_point(query)
            return []
        q = self._query_point(query)
        r2 = radius * radius
        found = []
        stack = [(self._root, 0.0)]
        while stack:
            node, bound = stack.pop()
            if bound > r2:
                continue
            d2 = _dist2(q, node.point)
            if d2 <= r2:
                found.append((d2, node.point))
            diff = q[node.axis] - node.point[node.axis]
            near, far = (node.left, node.right) if diff < 0 else (node.right, node.left)
            if far is not None:
                stack.append((far, diff * diff))
            if near is not None:
                stack.append((near, bound))
        found.sort()
        return [(p, math.sqrt(d2)) for d2, p in found]

    def in_box(self, lo, hi):
        """Every point inside the axis-aligned box [lo, hi] (inclusive), sorted."""
        if self._root is None:
            _check_point(lo)
            _check_point(hi)
            return []
        lo, hi = self._query_point(lo), self._query_point(hi)
        found = []
        stack = [self._root]
        while stack:
            node = stack.pop()
            p, a = node.point, node.axis
            if all(l <= c <= h for l, c, h in zip(lo, p, hi)):
                found.append(p)
            # Equal values can be on both sides, so use <= on the left and >= on the right.
            if node.left is not None and lo[a] < p[a]:
                stack.append(node.left)
            if node.right is not None and hi[a] >= p[a]:
                stack.append(node.right)
        return sorted(found)


def _parse_point(text):
    try:
        return tuple(float(x) for x in text.split(","))
    except ValueError:
        raise ValueError(f"not a point: {text!r} (use comma-separated numbers)") from None


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="kdtree.py",
        description="Query a set of points (one per line, coordinates separated by commas).",
        epilog="Exit 0 on success (even with no results), 1 for bad input, 2 for a usage error.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("nearest", help="the closest point to Q")
    p.add_argument("file")
    p.add_argument("q")
    p = sub.add_parser("knn", help="the K closest points to Q")
    p.add_argument("file")
    p.add_argument("k", type=int)
    p.add_argument("q")
    p = sub.add_parser("radius", help="all points within R of Q")
    p.add_argument("file")
    p.add_argument("r", type=float)
    p.add_argument("q")
    p = sub.add_parser("box", help="all points inside the box from LO to HI")
    p.add_argument("file")
    p.add_argument("lo")
    p.add_argument("hi")
    args = ap.parse_args(argv)
    try:
        if args.file == "-":
            text = sys.stdin.buffer.read().decode("utf-8")
        else:
            with open(args.file, encoding="utf-8", newline="") as f:
                text = f.read()
        pts = [_parse_point(ln) for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
        tree = KDTree(pts)
        if args.cmd == "nearest":
            results = [tree.nearest(_parse_point(args.q))]
        elif args.cmd == "knn":
            results = tree.k_nearest(_parse_point(args.q), args.k)
        elif args.cmd == "radius":
            results = tree.within_radius(_parse_point(args.q), args.r)
        else:
            results = [(p, None) for p in tree.in_box(_parse_point(args.lo), _parse_point(args.hi))]
    except OSError as err:
        print(f"kdtree: {err.strerror or err}", file=sys.stderr)
        return 1
    except (ValueError, TypeError, UnicodeDecodeError) as err:
        print(f"kdtree: {err}", file=sys.stderr)
        return 1
    for point, dist in results:
        coords = ",".join(f"{c:g}" for c in point)
        print(coords if dist is None else f"{coords}\t{dist:g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
