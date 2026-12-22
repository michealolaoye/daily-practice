# tarjan.py

Three graph questions answered with one depth-first search idea: strongly
connected components of a directed graph, and the bridges and cut vertices of an
undirected one. Pure stdlib.

## Why

"Which single link or node would split this network?" and "which of these things
depend on each other in a circle?" are questions I can see myself needing. Both
come from tracking how far back up the search tree a subtree can reach.

## API

```python
from tarjan import strongly_connected, cuts

strongly_connected([("a", "b"), ("b", "a"), ("b", "c")])   # [['c'], ['b', 'a']]
bridges, points = cuts([("a", "b"), ("b", "c")])           # ([0, 1], {'b'})
```

- Edges are pairs of any hashable values; `nodes=` adds isolated ones.
- Components come out sinks first (reverse topological order).
- `bridges` are indexes into the edge list, so parallel edges stay distinct.

## CLI usage

```
tarjan.py scc|cuts FILE        ('-' reads stdin)
```

One `a b` per line, or a single name for an isolated node; `#` starts a comment.

## Real example

```
$ printf 'a b\nb c\nc a\nc d\nd e\ne d\n' | python scripts/tarjan.py scc -
d e
a b c

$ printf 'a b\nb c\nc a\nc d\nd e\n' | python scripts/tarjan.py cuts -
bridge c d
bridge d e
cut c
cut d
```

## Exit codes

- `0` - answered (an empty answer is still `0`).
- `2` - unreadable file, not UTF-8, bad line or usage error.

## Design notes

- **`low`** is the earliest-visited node reachable from a subtree. A component
  is complete when a node's `low` is itself; a tree edge is a bridge when the
  child cannot reach above its own parent.
- **Skip the edge, not the parent.** In the undirected search only the edge used
  to arrive is ignored, so a second parallel edge counts as a way back.
- **The root is special.** It is a cut vertex only with two or more children in
  the search tree.
- **No recursion.** Each stack frame holds a half-used iterator, so long chains
  are fine.

## Running the tests

```
python -I tests/test_tarjan.py
```

10 tests, about 1 s. References are the definitions themselves: mutual
reachability for components, and deleting each edge or vertex and counting
components for bridges and cut vertices, on 4,000 random graphs each.

Mutation checks: not skipping the arriving edge, treating any root with a child
as a cut, ignoring the on-stack condition, and `>=` for bridges all fail tests.
