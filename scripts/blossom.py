#!/usr/bin/env python3
"""Maximum matching in a general graph (Edmonds' blossom algorithm), with a proof.

    blossom.py [--proof] [FILE]

FILE (or standard input) has one edge per line: two vertex names. Blank lines and
lines starting with # are skipped.

The proof is a set of vertices U. By the Tutte-Berge formula no matching can have
more than (n + |U| - odd(G - U)) / 2 edges, so a matching of that size is maximum.
"""

import argparse
import sys
from collections import deque


def _adjacency(n, edges):
    if n < 0:
        raise ValueError("n must not be negative")
    adj = [set() for _ in range(n)]
    for u, v in edges:
        if not (0 <= u < n and 0 <= v < n):
            raise ValueError("edge (%d, %d) is out of range" % (u, v))
        if u != v:  # a loop can never be part of a matching
            adj[u].add(v)
            adj[v].add(u)
    return [sorted(s) for s in adj]


def _search(adj, mate, root):
    """Grow an alternating tree from an unmatched root.

    Returns (end, parent, outer): end is the far end of an augmenting path or -1,
    and outer[v] is true for vertices an even-length alternating path reaches.
    """
    n = len(adj)
    parent = [-1] * n
    base = list(range(n))  # the base of the blossom each vertex has shrunk into
    outer = [False] * n
    outer[root] = True
    queue = deque([root])

    def common_base(a, b):
        seen = set()
        while True:
            a = base[a]
            seen.add(a)
            if mate[a] == -1:
                break
            a = parent[mate[a]]
        while True:
            b = base[b]
            if b in seen:
                return b
            b = parent[mate[b]]

    def mark(v, stem, child, inside):
        while base[v] != stem:
            inside.add(base[v])
            inside.add(base[mate[v]])
            parent[v] = child
            child = mate[v]
            v = parent[mate[v]]

    while queue:
        v = queue.popleft()
        for to in adj[v]:
            if base[v] == base[to] or mate[v] == to:
                continue
            if to == root or (mate[to] != -1 and parent[mate[to]] != -1):
                # an edge between two outer vertices closes an odd cycle
                stem = common_base(v, to)
                inside = set()
                mark(v, stem, to, inside)
                mark(to, stem, v, inside)
                for u in range(n):
                    if base[u] in inside:
                        base[u] = stem
                        if not outer[u]:
                            outer[u] = True
                            queue.append(u)
            elif parent[to] == -1:
                parent[to] = v
                if mate[to] == -1:
                    return to, parent, outer
                outer[mate[to]] = True
                queue.append(mate[to])
    return -1, parent, outer


def maximum_matching(n, edges):
    """Return mate, where mate[v] is v's partner or -1. Vertices are 0..n-1."""
    adj = _adjacency(n, edges)
    mate = [-1] * n
    for root in range(n):
        if mate[root] != -1:
            continue
        end, parent, _ = _search(adj, mate, root)
        while end != -1:  # flip the path
            prev = parent[end]
            following = mate[prev]
            mate[end], mate[prev] = prev, end
            end = following
    return mate


def barrier(n, edges, mate):
    """The Tutte-Berge set U for a maximum matching (Gallai-Edmonds).

    D is every vertex an even alternating path reaches from an unmatched vertex;
    U is the neighbours of D that are not in D.
    """
    adj = _adjacency(n, edges)
    reached = [False] * n
    for root in range(n):
        if mate[root] == -1:
            end, _, outer = _search(adj, mate, root)
            if end != -1:
                raise ValueError("matching is not maximum")
            reached = [a or b for a, b in zip(reached, outer)]
    return sorted({w for v in range(n) if reached[v] for w in adj[v] if not reached[w]})


def bound(n, edges, removed):
    """Tutte-Berge upper bound on the matching size for the vertex set removed."""
    adj = _adjacency(n, edges)
    seen = [False] * n
    for v in removed:
        seen[v] = True
    size_removed = sum(seen)
    odd = 0
    for start in range(n):
        if seen[start]:
            continue
        seen[start] = True
        stack, size = [start], 0
        while stack:
            v = stack.pop()
            size += 1
            for w in adj[v]:
                if not seen[w]:
                    seen[w] = True
                    stack.append(w)
        odd += size % 2
    return (n + size_removed - odd) // 2


def parse(lines):
    names, ids, edges = [], {}, []
    for number, line in enumerate(lines, 1):
        fields = line.split()
        if not fields or fields[0].startswith("#"):
            continue
        if len(fields) != 2:
            raise ValueError("line %d: expected two vertex names" % number)
        for name in fields:
            if name not in ids:
                ids[name] = len(names)
                names.append(name)
        edges.append((ids[fields[0]], ids[fields[1]]))
    return names, edges


def main(argv=None):
    ap = argparse.ArgumentParser(description="maximum matching in a general graph")
    ap.add_argument("--proof", action="store_true", help="also print the barrier set")
    ap.add_argument("file", nargs="?", default="-")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        if args.file == "-":
            names, edges = parse(sys.stdin)
        else:
            with open(args.file, encoding="utf-8") as f:
                names, edges = parse(f)
    except (OSError, ValueError) as e:
        print("blossom: %s" % e, file=sys.stderr)
        return 1
    n = len(names)
    mate = maximum_matching(n, edges)
    print("size %d" % (sum(m != -1 for m in mate) // 2))
    for v, w in enumerate(mate):
        if w > v:
            print("%s %s" % (names[v], names[w]))
    if args.proof:
        removed = barrier(n, edges, mate)
        print("barrier:" + "".join(" " + names[v] for v in removed))
        print("bound %d" % bound(n, edges, removed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
