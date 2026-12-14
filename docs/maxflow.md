# maxflow.py

Maximum flow and minimum cut on a directed graph, using Dinic's algorithm. Pure
stdlib.

## Why

A lot of problems that do not look like graphs (matching people to slots,
splitting a set cheaply) turn into max flow. I wanted an implementation whose
answer can be checked, and this one can: the cut it returns proves the flow is
as large as possible.

## API

```python
from maxflow import max_flow

r = max_flow([("s", "a", 3), ("a", "t", 2)], "s", "t")
r.value        # 2
r.flows        # [2, 2]        one per input edge, same order
r.source_side  # {'s', 'a'}    one side of a minimum cut
r.cut          # [1]           indexes of the edges crossing it
```

- Nodes are any hashable values. Parallel edges and self-loops are allowed.
- Capacities are non-negative integers of any size. Floats and bools raise
  `TypeError`; negatives and `source == sink` raise `ValueError`.
- `parse_edges(text)` reads the file format below.

## CLI usage

```
maxflow.py FILE SOURCE SINK     ('-' reads stdin)
```

One `tail head capacity` per line; `#` starts a comment.

## Real example

```
$ python scripts/maxflow.py net.txt s t
max flow: 23
flows:
  s -> a  12/16
  s -> b  11/13
  a -> c  12/12
  b -> d  11/14
  d -> c  7/7
  c -> t  19/20
  d -> t  4/4
min cut:
  a -> c  12
  d -> c  7
  d -> t  4
```

A random graph with 1,000 nodes and 10,000 edges takes about 0.07 s.

## Exit codes

- `0` - a positive flow was found.
- `1` - the maximum flow is zero.
- `2` - unreadable file, parse error (the message names the line), unknown node
  or usage error.

## Design notes

- **Residual edges in pairs.** Each input edge gets a partner of capacity zero
  pointing back. Pushing flow moves capacity from one to the other, which is how
  an earlier choice gets undone.
- **Level graph, then paths.** A breadth-first search numbers nodes by distance;
  augmenting paths only step one level down. A per-node pointer skips edges
  already found useless in this phase.
- **No recursion.** The path search keeps its own stack, so a 5,000-edge chain
  is not a problem.
- **The cut falls out.** When the sink is unreachable, the nodes the last search
  did reach are the source side.

## Running the tests

```
python -I tests/test_maxflow.py
```

16 tests, about 1 s. The reference is trying every possible cut on 3,000 small
random graphs. Every result is also checked for capacity limits, conservation
and a cut equal to the value. Bipartite matching is compared with trying all
permutations.

Mutation checks: not updating the reverse edge fails 8 tests, and truncating the
reported cut fails 4. Never advancing past a dead end makes the suite hang.
