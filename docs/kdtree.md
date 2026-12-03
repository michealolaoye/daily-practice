# kdtree.py

A k-d tree for nearest-neighbour, k-nearest, radius and box queries on points
in any number of dimensions. Pure stdlib.

## Why

"Which of these points is closest to here?" is a linear scan until you have
many points and many questions. A k-d tree splits the space one axis at a time,
so a query can throw away whole regions that are farther than the best answer
found so far. I wanted to write the pruning rule myself and check it against the
linear scan on awkward data (ties, duplicates, points on a line).

## API

```python
from kdtree import KDTree

t = KDTree([(2, 3), (5, 4), (9, 6), (4, 7), (8, 1), (7, 2)])

t.nearest((9, 2))              # ((8, 1), 1.414...)
t.k_nearest((5, 5), 3)         # [((5, 4), 1.0), ((4, 7), 2.236...), ((7, 2), 3.605...)]
t.within_radius((5, 5), 3)     # [((5, 4), 1.0), ((4, 7), 2.236...)]
t.in_box((3, 1), (8, 5))       # [(5, 4), (7, 2), (8, 1)]
t.insert((6, 6))               # add one point
len(t), t.height(), t.points()
```

- Points are tuples (or lists, which are converted) of ints or floats, all the
  same length. Booleans, NaN, infinity and non-numbers are rejected.
- Distances are Euclidean. `nearest`, `k_nearest` and `within_radius` return
  `(point, distance)` pairs, nearest first; `in_box` returns points, sorted, and
  includes the edges.
- `k_nearest` with `k` larger than the tree returns everything. If several
  points tie exactly at the k-th distance, which of them is returned is not
  specified; the distances always are.
- An empty tree answers `[]` to everything except `nearest`, which raises
  `ValueError`.
- Wrong-length queries, a negative `k` or radius, and non-integer `k` raise
  `ValueError`.

## CLI usage

```
kdtree.py nearest FILE Q
kdtree.py knn     FILE K Q
kdtree.py radius  FILE R Q
kdtree.py box     FILE LO HI
```

`FILE` holds one point per line, coordinates separated by commas (`#` comments
and blank lines are skipped; `-` reads stdin). `Q`, `LO` and `HI` are written
the same way. Because a leading `-` looks like an option, put `--` before a
query that starts with a negative number: `kdtree.py nearest pts.txt -- -1,2`.

## Real example

```
$ cat pts.txt
# x,y
2,3
5,4
9,6
4,7
8,1
7,2

$ python scripts/kdtree.py nearest pts.txt 9,2
8,1	1.41421

$ python scripts/kdtree.py knn pts.txt 2 5,5
5,4	1
4,7	2.23607

$ python scripts/kdtree.py box pts.txt 3,1 8,5
5,4
7,2
8,1
```

## Exit codes

- `0` - success, including a query with no results.
- `1` - unreadable file, malformed or mismatched points, an empty file for
  `nearest`, or an invalid query.
- `2` - usage error.

## Design notes

- **Median splits.** Each node holds the median point along one axis and the
  axes cycle by depth. Sorting at every level makes the build O(n log^2 n) but
  keeps the code tiny, and the tree height is about log2(n).
- **Ties go right.** After sorting, the split point moves left past any equal
  values, so the left subtree holds strictly smaller values and the right holds
  greater-or-equal. `insert` follows the same rule, and the box search uses
  `<` on the left and `>=` on the right to match. Getting this wrong loses
  duplicates, which is why the tests use tiny coordinate ranges.
- **Pruning bound.** The far side of a split can only help if the splitting
  plane is closer than the current k-th best, so it is pushed with a bound of
  `(q[axis] - split)^2` and skipped when the bound already exceeds the worst of
  the k kept. Near sides inherit their parent's bound. The bound is the loose
  one (plane distance only), which is always safe.
- **Explicit stack, not recursion.** Queries and `height()` use a list as a
  stack, so a tree built by inserting sorted points (a 400-deep chain in the
  tests) doesn't hit Python's recursion limit.
- **A heap of k.** `k_nearest` keeps a max-heap of the best k so far, so the
  worst candidate is always at the top and cheap to compare against.
- **Squared distances inside.** Comparisons use squared distance and the square
  root is taken once, on the way out.
- **Inserts don't rebalance.** Fine for a few additions; for many, rebuild.

## Running the tests

```
python tests/test_kdtree.py
```

25 tests: hand-checked examples, inclusive radius and box edges, one to five
dimensions, empty trees, bad points and bad queries, duplicates, inserts
(including a 400-point chain), and random comparisons with a linear scan for
every query type on integer points with heavy ties, on float points, on points
along a line, all-equal points and negative coordinates. A 20,000-point tree is
checked for balance and correctness. I also broke the pruning bound on purpose
to confirm the comparisons fail (six tests did). The CLI is covered for each
command, stdin and CRLF, the `--` form and errors.
