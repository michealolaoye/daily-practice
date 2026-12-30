# blossom.py

Maximum matching in a general graph with Edmonds' blossom algorithm, plus a
certificate that the answer really is maximum.

## Why

In a bipartite graph, searching for augmenting paths is enough. An odd cycle
breaks that: the same vertex can be reached at even and odd distance. Edmonds'
idea is to shrink the cycle into one vertex and carry on. I also wanted an answer
that can be checked without trusting the search.

## API

```python
from blossom import maximum_matching, barrier, bound

mate = maximum_matching(n, edges)      # mate[v] is the partner of v, or -1
U = barrier(n, edges, mate)            # Tutte-Berge set
bound(n, edges, U)                     # equals the matching size
```

Vertices are `0..n-1`. Loops and repeated edges are ignored. `ValueError` for an
edge out of range, or if `barrier` is given a matching that can still grow.

## Command line

```
blossom.py [--proof] [FILE]
```

One edge per line (two names); `#` starts a comment line.

```
$ printf 'hub a\nhub b\nhub c\n' | python scripts/blossom.py --proof
size 1
hub a
barrier: hub
bound 1
```

Exit codes: 0 ok, 1 unreadable or malformed input, 2 bad arguments.

## Design notes

For any vertex set `U`, a matching has at most `(n + |U| - odd(G - U)) / 2`
edges, where `odd` counts the components of odd size. `bound` computes that
with a plain graph walk, sharing no code with the search. `U` comes from the
Gallai-Edmonds decomposition: take everything an even alternating path reaches
from an unmatched vertex, then its other neighbours.

A random graph with 1000 vertices and 3000 edges took about 0.06 s here.

## Running the tests

`python -I tests/test_blossom.py` (13 tests): every graph up to six vertices and
3000 random graphs up to 14 vertices against brute force, larger graphs checked
by the certificate alone, named graphs and the command line.

Mutation check: 25 changes, 18 caught. The seven survivors cannot change an
answer: keeping loops; dropping either half of the "same blossom or own partner"
skip (the extra work changes nothing); dropping the direct test for an edge back
to the root (such an edge is already inside a blossom or handled earlier); not
jumping to the blossom base on either walk in `common_base` (slower walk, same
first shared base); and counting `U` one too large (`n + |U| - odd` is always
even, so halving rounds it away).
