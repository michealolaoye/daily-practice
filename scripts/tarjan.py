#!/usr/bin/env python3
"""Tarjan's algorithms: strongly connected components, bridges and cut vertices."""

import sys


def strongly_connected(edges, nodes=()):
    """Components of a directed graph, each a list, sinks first (reverse topological order)."""
    graph = {n: [] for n in nodes}
    for a, b in edges:
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, [])

    index, low = {}, {}
    stack, on_stack, result = [], set(), []
    for root in graph:
        if root in index:
            continue
        work = [(root, iter(graph[root]))]
        index[root] = low[root] = len(index)
        stack.append(root)
        on_stack.add(root)
        while work:
            node, children = work[-1]
            for child in children:
                if child not in index:
                    index[child] = low[child] = len(index)
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(graph[child])))
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            else:
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
                if low[node] == index[node]:
                    component = []
                    while True:
                        member = stack.pop()
                        on_stack.discard(member)
                        component.append(member)
                        if member == node:
                            break
                    result.append(component)
    return result


def cuts(edges, nodes=()):
    """Bridges and cut vertices of an undirected graph.

    Returns (bridges, points): bridges as indexes into edges, points as a set.
    Parallel edges are distinct, so neither of a pair is a bridge.
    """
    graph = {n: [] for n in nodes}
    for i, (a, b) in enumerate(edges):
        graph.setdefault(a, []).append((b, i))
        graph.setdefault(b, []).append((a, i))

    index, low = {}, {}
    bridges, points = [], set()
    for root in graph:
        if root in index:
            continue
        index[root] = low[root] = len(index)
        root_children = 0
        work = [(root, None, iter(graph[root]))]
        while work:
            node, via, children = work[-1]
            for child, edge in children:
                if edge == via:
                    continue  # skip the edge we came by, not every edge to the parent
                if child not in index:
                    index[child] = low[child] = len(index)
                    work.append((child, edge, iter(graph[child])))
                    break
                low[node] = min(low[node], index[child])
            else:
                work.pop()
                if not work:
                    continue
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
                if low[node] > index[parent]:
                    bridges.append(via)
                if parent == root:
                    root_children += 1
                elif low[node] >= index[parent]:
                    points.add(parent)
        if root_children > 1:
            points.add(root)
    return sorted(bridges), points


def parse_edges(text):
    """Read 'a b' per line, or a single name for an isolated node."""
    edges, nodes = [], []
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split("#", 1)[0].split()
        if len(fields) == 1:
            nodes.append(fields[0])
        elif len(fields) == 2:
            edges.append((fields[0], fields[1]))
        elif fields:
            raise ValueError(f"line {number}: expected 'a b' or a single node")
    return edges, nodes


def main(argv):
    if len(argv) != 2 or argv[0] not in ("scc", "cuts"):
        print("usage: tarjan.py scc|cuts FILE  ('-' reads stdin)", file=sys.stderr)
        return 2
    mode, path = argv
    try:
        if path == "-":
            text = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        edges, nodes = parse_edges(text)
    except (OSError, ValueError) as error:
        print(f"tarjan: {error}", file=sys.stderr)
        return 2
    if mode == "scc":
        for component in strongly_connected(edges, nodes):
            print(" ".join(sorted(component)))
    else:
        bridges, points = cuts(edges, nodes)
        for i in bridges:
            print(f"bridge {edges[i][0]} {edges[i][1]}")
        for point in sorted(points):
            print(f"cut {point}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
