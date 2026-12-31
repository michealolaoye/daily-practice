#!/usr/bin/env python3
"""Minimum-cost maximum flow by successive shortest paths.

    mincostflow.py SOURCE SINK [--limit N] [FILE]

FILE (or standard input) has one arc per line: from to capacity cost. Blank lines
and lines starting with # are skipped. Capacities are non-negative integers;
costs are integers and may be negative, as long as no cycle has negative cost.
"""

import argparse
import sys
from collections import deque


def _residual(n, arcs):
    """Arc i becomes residual edges 2i (forward) and 2i+1 (backward)."""
    head, room, cost = [], [], []
    out = [[] for _ in range(n)]
    for u, v, capacity, price in arcs:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError("arc %d -> %d is out of range" % (u, v))
        if capacity < 0:
            raise ValueError("capacity must not be negative")
        out[u].append(len(head))
        out[v].append(len(head) + 1)
        head += [v, u]
        room += [capacity, 0]
        cost += [price, -price]
    return head, room, cost, out


def _shortest(head, room, cost, out, starts):
    """Bellman-Ford with a queue. Returns (distance, edge used to reach each node)."""
    n = len(out)
    distance = [None] * n
    via = [-1] * n
    length = [0] * n  # edges on the path found so far
    queued = [False] * n
    queue = deque()
    for s in starts:
        distance[s] = 0
        queued[s] = True
        queue.append(s)
    while queue:
        u = queue.popleft()
        queued[u] = False
        for e in out[u]:
            if not room[e]:
                continue
            v, d = head[e], distance[u] + cost[e]
            if distance[v] is None or d < distance[v]:
                distance[v], via[v] = d, e
                length[v] = length[u] + 1
                if length[v] >= n:
                    raise ValueError("the network has a negative-cost cycle")
                if not queued[v]:
                    queued[v] = True
                    queue.append(v)
    return distance, via


def min_cost_flow(n, arcs, source, sink, limit=None):
    """Return (flow, total_cost, per_arc_flow).

    Sends as much as possible, or at most limit units, as cheaply as possible.
    """
    if not (0 <= source < n and 0 <= sink < n):
        raise ValueError("source or sink is out of range")
    if source == sink:
        raise ValueError("source and sink must differ")
    if limit is not None and limit < 0:
        raise ValueError("limit must not be negative")
    head, room, cost, out = _residual(n, arcs)
    _shortest(head, room, cost, out, range(n))  # reject negative cycles anywhere
    flow = total = 0
    while limit is None or flow < limit:
        distance, via = _shortest(head, room, cost, out, [source])
        if distance[sink] is None:
            break
        path = []
        v = sink
        while v != source:
            path.append(via[v])
            v = head[via[v] ^ 1]
        push = min(room[e] for e in path)
        if limit is not None:
            push = min(push, limit - flow)
        for e in path:
            room[e] -= push
            room[e ^ 1] += push
        flow += push
        total += push * distance[sink]
    return flow, total, [room[2 * i + 1] for i in range(len(arcs))]


def potentials(n, arcs, per_arc):
    """Node prices proving per_arc is a cheapest flow of its own size.

    Every arc with spare room has cost + price[u] - price[v] >= 0, and every arc
    carrying flow has the reverse. Raises ValueError if the flow is not cheapest.
    """
    head, room, cost, out = _residual(n, arcs)
    for i, f in enumerate(per_arc):
        room[2 * i] -= f
        room[2 * i + 1] += f
    return _shortest(head, room, cost, out, range(n))[0]


def parse(lines):
    names, ids, arcs = [], {}, []
    for number, line in enumerate(lines, 1):
        fields = line.split()
        if not fields or fields[0].startswith("#"):
            continue
        try:
            u, v, capacity, price = fields
            capacity, price = int(capacity), int(price)
        except ValueError:
            raise ValueError("line %d: expected: from to capacity cost" % number) from None
        for name in (u, v):
            if name not in ids:
                ids[name] = len(names)
                names.append(name)
        arcs.append((ids[u], ids[v], capacity, price))
    return names, arcs


def main(argv=None):
    ap = argparse.ArgumentParser(description="minimum-cost maximum flow")
    ap.add_argument("source")
    ap.add_argument("sink")
    ap.add_argument("file", nargs="?", default="-")
    ap.add_argument("--limit", type=int, help="send at most this many units")
    try:
        args = ap.parse_intermixed_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.file == "-":
            names, arcs = parse(sys.stdin)
        else:
            with open(args.file, encoding="utf-8") as f:
                names, arcs = parse(f)
        for wanted in (args.source, args.sink):
            if wanted not in names:
                raise ValueError("no such node: " + wanted)
        flow, total, per_arc = min_cost_flow(
            len(names), arcs, names.index(args.source), names.index(args.sink), args.limit)
    except (OSError, ValueError) as e:
        print("mincostflow: %s" % e, file=sys.stderr)
        return 1
    print("flow %d cost %d" % (flow, total))
    for (u, v, _, _), f in zip(arcs, per_arc):
        if f:
            print("%s %s %d" % (names[u], names[v], f))
    return 0


if __name__ == "__main__":
    sys.exit(main())
