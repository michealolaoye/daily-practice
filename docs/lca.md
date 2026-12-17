# lca.py

Lowest common ancestors on a tree, done two ways: binary lifting, and a range
minimum query over an Euler tour with a sparse table. Also k-th ancestor and the
distance between two nodes. Pure stdlib.

## Why

"Where do these two paths first meet?" turns up in version histories,
org charts and file trees. The two classic answers trade differently: lifting
uses `O(n log n)` memory and gives k-th ancestors for free, while the Euler tour
turns LCA into "smallest depth in a range". Having both in one class means they
can check each other as well as a brute-force reference.

## API

```python
from lca import Tree

t = Tree([("r", "a"), ("a", "c"), ("a", "d"), ("r", "e")], "r")
t.lca("c", "d")          # 'a'    (binary lifting)
t.lca_euler("c", "e")    # 'r'    (Euler tour + sparse table)
t.distance("c", "e")     # 3
t.ancestor("c", 2)       # 'r'    (None if k is above the root)
```

- Edges are undirected pairs of hashable values; the tree is rooted where you
  say. A cycle, a repeated edge or a disconnected graph raises `ValueError`.
- Unknown nodes raise `KeyError`; negative `k` raises `ValueError`.

## CLI usage

```
lca.py FILE ROOT A B [A B ...]        ('-' reads stdin)
```

## Real example

```
$ printf 'r a\na c\na d\nr e\ne f\n' | python scripts/lca.py - r c d c f d e
c d: lca a, distance 2
c f: lca r, distance 4
d e: lca r, distance 3
```

A random tree of 200,000 nodes: about 5.2 s to build both structures (the
lifting table is a dict per level, which is the slow part), then 100,000
queries in about 1.2 s by lifting and 0.6 s by Euler tour. Python dicts make the
build expensive; the structure, not the language, is the point here.

## Exit codes

- `0` - answered.
- `2` - unreadable file, not UTF-8, a bad tree or line (the message names it),
  an unknown node or a usage error.

## Design notes

- **Euler tour.** Write a node every time the walk enters it or returns to it.
  The LCA of `a` and `b` is the shallowest node between their first
  appearances. The sparse table answers that with two overlapping ranges of
  length `2^k`.
- **Binary lifting.** `up[k][v]` is the `2^k`-th ancestor. Lift the deeper node
  to the other's depth, then lift both while their ancestors differ.
- **No recursion**, so a 100,000 node path works.
- **Cycle checks.** A repeated edge shows up as a neighbour listed twice, so the
  search itself notices it. I first had an extra edge-count check that no input
  could reach and removed it.

## Running the tests

```
python -I tests/test_lca.py
```

11 tests, about 7 s. Every pair of nodes on 450 random trees (random, path and
star shaped, up to 30 nodes) is compared with walking both ancestor chains, for
both methods. Distances are compared with breadth-first search, every k-th
ancestor with the explicit chain, plus 100,000 node paths and stars, a single
node, bad trees and the CLI.

Mutation checks: reversing the lifting order fails 2 tests, flipping the
"ancestors differ" test 3, returning the wrong end of the range minimum 1, an
off-by-one in the range length 2, and an off-by-one in the k limit 1.
