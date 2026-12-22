#!/usr/bin/env python3
"""Lowest common ancestors two ways: binary lifting and Euler tour + sparse table."""

import sys


class Tree:
    def __init__(self, edges, root):
        """A tree from undirected (a, b) edges. It must be connected and acyclic."""
        adj = {root: []}
        for a, b in edges:
            adj.setdefault(a, []).append(b)
            adj.setdefault(b, []).append(a)
        self.root = root
        self.parent = {root: None}
        self.depth = {root: 0}
        self.euler, self.first = [], {}
        stack = [(root, iter(adj[root]))]
        self.euler.append(root)
        self.first[root] = 0
        while stack:
            node, children = stack[-1]
            for child in children:
                if child == self.parent[node]:
                    continue
                if child in self.parent:
                    raise ValueError("the graph has a cycle")
                self.parent[child] = node
                self.depth[child] = self.depth[node] + 1
                self.first[child] = len(self.euler)
                self.euler.append(child)
                stack.append((child, iter(adj[child])))
                break
            else:
                stack.pop()
                if stack:
                    self.euler.append(stack[-1][0])
        if len(self.parent) != len(adj):
            raise ValueError("the graph is not connected")
        self._build_lifting()
        self._build_sparse()

    def _build_lifting(self):
        levels = max(1, max(self.depth.values()).bit_length())
        self.up = [dict(self.parent)]
        self.up[0][self.root] = self.root
        for k in range(1, levels):
            prev = self.up[-1]
            self.up.append({v: prev[prev[v]] for v in prev})

    def _build_sparse(self):
        key = lambda v: self.depth[v]  # noqa: E731
        table = [list(self.euler)]
        j = 1
        while 2 * j <= len(self.euler):
            prev = table[-1]
            table.append([min(prev[i], prev[i + j], key=key) for i in range(len(prev) - j)])
            j *= 2
        self.sparse = table

    def _check(self, *nodes):
        for n in nodes:
            if n not in self.parent:
                raise KeyError(n)

    def ancestor(self, node, k):
        """The k-th ancestor of node, or None if it is above the root."""
        self._check(node)
        if k < 0:
            raise ValueError("k must not be negative")
        if k > self.depth[node]:
            return None
        for bit, table in enumerate(self.up):
            if k >> bit & 1:
                node = table[node]
        return node if k >> len(self.up) == 0 else None

    def lca(self, a, b):
        """Lowest common ancestor by binary lifting."""
        self._check(a, b)
        if self.depth[a] < self.depth[b]:
            a, b = b, a
        a = self.ancestor(a, self.depth[a] - self.depth[b])
        if a == b:
            return a
        for table in reversed(self.up):
            if table[a] != table[b]:
                a, b = table[a], table[b]
        return self.up[0][a]

    def lca_euler(self, a, b):
        """Lowest common ancestor as a range minimum over the Euler tour."""
        self._check(a, b)
        lo, hi = sorted((self.first[a], self.first[b]))
        k = (hi - lo + 1).bit_length() - 1
        row = self.sparse[k]
        x, y = row[lo], row[hi - (1 << k) + 1]
        return x if self.depth[x] <= self.depth[y] else y

    def distance(self, a, b):
        c = self.lca(a, b)
        return self.depth[a] + self.depth[b] - 2 * self.depth[c]


def parse(text):
    edges = []
    for number, line in enumerate(text.splitlines(), 1):
        fields = line.split("#", 1)[0].split()
        if len(fields) == 2:
            edges.append(tuple(fields))
        elif fields:
            raise ValueError(f"line {number}: expected 'a b'")
    return edges


def main(argv):
    if len(argv) < 4 or len(argv) % 2:
        print("usage: lca.py FILE ROOT A B [A B ...]  (FILE '-' reads stdin)", file=sys.stderr)
        return 2
    path, root, *pairs = argv
    try:
        if path == "-":
            text = sys.stdin.buffer.read().decode("utf-8-sig")
        else:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        tree = Tree(parse(text), root)
        for a, b in zip(pairs[::2], pairs[1::2]):
            print(f"{a} {b}: lca {tree.lca(a, b)}, distance {tree.distance(a, b)}")
    except (OSError, ValueError) as error:
        print(f"lca: {error}", file=sys.stderr)
        return 2
    except KeyError as error:
        print(f"lca: no node called {error.args[0]!r}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
