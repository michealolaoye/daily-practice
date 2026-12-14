#!/usr/bin/env python3
"""Maximum flow and minimum cut with Dinic's algorithm."""

import sys
from collections import deque, namedtuple

Result = namedtuple("Result", "value flows source_side cut")


class _Edge:
    __slots__ = ("to", "cap", "rev")

    def __init__(self, to, cap):
        self.to = to
        self.cap = cap
        self.rev = None


def _levels(graph, source):
    level = {source: 0}
    queue = deque([source])
    while queue:
        node = queue.popleft()
        for edge in graph[node]:
            if edge.cap > 0 and edge.to not in level:
                level[edge.to] = level[node] + 1
                queue.append(edge.to)
    return level


def _augment(graph, level, pointer, source, sink):
    """Push flow along one shortest path; return the amount (0 if none is left)."""
    path = []
    node = source
    while node != sink:
        edges = graph[node]
        while pointer[node] < len(edges):
            edge = edges[pointer[node]]
            if edge.cap > 0 and level.get(edge.to) == level[node] + 1:
                break
            pointer[node] += 1
        if pointer[node] < len(edges):
            edge = edges[pointer[node]]
            path.append(edge)
            node = edge.to
        elif path:
            node = path.pop().rev.to  # dead end: step back and skip that edge
            pointer[node] += 1
        else:
            return 0
    pushed = min(edge.cap for edge in path)
    for edge in path:
        edge.cap -= pushed
        edge.rev.cap += pushed
    return pushed


def max_flow(edges, source, sink):
    """Maximum flow over directed edges given as (tail, head, capacity).

    Returns the value, the flow on each input edge (same order), the set of
    nodes on the source side of a minimum cut and the indexes of the cut edges.
    """
    if source == sink:
        raise ValueError("source and sink must differ")
    edges = list(edges)
    graph = {source: [], sink: []}
    forward = []
    for tail, head, capacity in edges:
        if isinstance(capacity, bool) or not isinstance(capacity, int):
            raise TypeError("capacities must be integers")
        if capacity < 0:
            raise ValueError("capacities must not be negative")
        there = _Edge(head, capacity)
        back = _Edge(tail, 0)
        there.rev, back.rev = back, there
        graph.setdefault(tail, []).append(there)
        graph.setdefault(head, []).append(back)
        forward.append(there)

    value = 0
    while True:
        level = _levels(graph, source)
        if sink not in level:
            break
        pointer = dict.fromkeys(graph, 0)
        while True:
            pushed = _augment(graph, level, pointer, source, sink)
            if not pushed:
                break
            value += pushed

    side = set(level)
    flows = [edge.rev.cap for edge in forward]
    cut = [i for i, (tail, head, _) in enumerate(edges) if tail in side and head not in side]
    return Result(value, flows, side, cut)


def parse_edges(text):
    """Read lines of 'tail head capacity'; '#' starts a comment."""
    edges = []
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split("#", 1)[0].split()
        if not fields:
            continue
        if len(fields) != 3:
            raise ValueError(f"line {number}: expected 'tail head capacity'")
        tail, head, raw = fields
        if not (raw.isascii() and raw.isdigit()):
            raise ValueError(f"line {number}: capacity must be a non-negative integer")
        edges.append((tail, head, int(raw)))
    return edges


def main(argv):
    if len(argv) != 3:
        print("usage: maxflow.py FILE SOURCE SINK  (FILE '-' reads stdin)", file=sys.stderr)
        return 2
    path, source, sink = argv
    try:
        if path == "-":
            text = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        edges = parse_edges(text)
        names = {name for tail, head, _ in edges for name in (tail, head)}
        for name in (source, sink):
            if name not in names:
                raise ValueError(f"no node called {name!r}")
        result = max_flow(edges, source, sink)
    except (OSError, ValueError) as error:
        print(f"maxflow: {error}", file=sys.stderr)
        return 2

    print(f"max flow: {result.value}")
    print("flows:")
    for (tail, head, capacity), flow in zip(edges, result.flows):
        if flow:
            print(f"  {tail} -> {head}  {flow}/{capacity}")
    print("min cut:")
    for i in result.cut:
        tail, head, capacity = edges[i]
        print(f"  {tail} -> {head}  {capacity}")
    return 0 if result.value else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
