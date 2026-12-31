# mincostflow.py

Minimum-cost maximum flow by successive shortest paths.

## Why

`maxflow.py` says how much can be sent. This says how to send it cheaply. The idea
I wanted to understand is the backward edge with a negative price: it lets a later
path take back an earlier choice and get the money back.

## API

```python
from mincostflow import min_cost_flow, potentials

flow, cost, per_arc = min_cost_flow(n, arcs, source, sink, limit=None)
price = potentials(n, arcs, per_arc)   # proof that per_arc is cheapest
```

Arcs are `(from, to, capacity, cost)` with nodes `0..n-1`. Negative costs are
fine; a negative-cost cycle raises `ValueError`.

## Command line

```
mincostflow.py SOURCE SINK [--limit N] [FILE]
```

One arc per line, `from to capacity cost`.

```
$ printf 's a 2 1\na t 2 1\ns t 1 5\n' | python scripts/mincostflow.py s t
flow 3 cost 9
s a 2
a t 2
s t 1
```

Exit codes: 0 ok, 1 unreadable or bad input, 2 bad arguments.

## Design notes

- Shortest paths use Bellman-Ford with a queue, because backward edges have
  negative cost. No Dijkstra with potentials, to keep it short.
- A flow is cheapest for its size exactly when the leftover network has no
  negative cycle. `potentials` turns that into numbers that can be checked arc
  by arc.

## Running the tests

`python -I tests/test_mincostflow.py` (12 tests): 1500 random networks against
brute force over every integer flow, networks with negative cycles, larger ones
checked through their potentials, and the command line.

Mutation check: 18 changes, 16 caught. The first run showed the source-equals-sink
test passing for the wrong reason, and it now checks the message. The two left
cannot change an answer: detecting a negative cycle one step later, and putting a
node in the queue twice.
