#!/usr/bin/env python3
"""A BK-tree: fast "which words are within N typos of this one?" lookups.

A Burkhard-Keller tree stores words under their edit distance to a parent
word. Because edit distance obeys the triangle inequality, a search for words
within `r` of a query only has to follow children whose stored distance is
within `r` of the query's distance to the node, which skips most of the tree.
The metric here is plain Levenshtein distance (insert, delete, substitute),
counted in Unicode code points. Pure stdlib."""

import argparse
import bisect
import sys


def levenshtein(a, b):
    """Edit distance between two strings, using two rows of the usual table."""
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


class BKTree:
    def __init__(self, words=()):
        self._root = None  # [word, {distance: child}]
        self._size = 0
        for w in words:
            self.add(w)

    def __len__(self):
        return self._size

    def __contains__(self, word):
        return bool(self.search(word, 0))

    def add(self, word):
        """Add a word. Returns False if it was already there."""
        if not isinstance(word, str):
            raise TypeError("words must be strings")
        if self._root is None:
            self._root = [word, {}]
            self._size = 1
            return True
        node = self._root
        while True:
            d = levenshtein(word, node[0])
            if d == 0:
                return False
            child = node[1].get(d)
            if child is None:
                node[1][d] = [word, {}]
                self._size += 1
                return True
            node = child

    def search(self, query, max_dist):
        """Every stored word within `max_dist` edits of `query`, as a sorted list
        of (distance, word)."""
        if max_dist < 0:
            raise ValueError("max_dist must be >= 0")
        found = []
        if self._root is None:
            return found
        stack = [self._root]
        while stack:
            word, children = stack.pop()
            d = levenshtein(query, word)
            if d <= max_dist:
                found.append((d, word))
            for dist, child in children.items():
                if d - max_dist <= dist <= d + max_dist:
                    stack.append(child)
        found.sort()
        return found

    def nearest(self, query, k=1):
        """The `k` closest words, as sorted (distance, word); ties broken by the
        word. The search radius shrinks as better candidates turn up."""
        if k < 1:
            raise ValueError("k must be >= 1")
        best = []
        if self._root is None:
            return best
        stack = [self._root]
        while stack:
            word, children = stack.pop()
            d = levenshtein(query, word)
            bisect.insort(best, (d, word))
            del best[k:]
            radius = best[-1][0] if len(best) == k else float("inf")
            for dist, child in children.items():
                if d - radius <= dist <= d + radius:
                    stack.append(child)
        return best


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="bktree.py",
        description="Find words in a word list that are close to a query.",
        epilog="Exit 0 if something was printed, 1 if nothing matched or the file is unreadable, 2 for a usage error.",
    )
    ap.add_argument("wordlist", help="file with one word per line")
    ap.add_argument("query", nargs="+", help="word(s) to look up")
    ap.add_argument("-d", "--distance", type=int, default=2, help="largest distance to report (default 2)")
    ap.add_argument("-k", "--nearest", type=int, help="report the k closest words instead of using --distance")
    args = ap.parse_args(argv)
    if args.distance < 0:
        ap.error("-d must be >= 0")
    if args.nearest is not None and args.nearest < 1:
        ap.error("-k must be >= 1")
    try:
        with open(args.wordlist, encoding="utf-8") as f:
            tree = BKTree(line.strip() for line in f if line.strip())
    except (OSError, UnicodeDecodeError) as err:
        print(f"bktree: {err}", file=sys.stderr)
        return 1
    printed = False
    for q in args.query:
        hits = tree.nearest(q, args.nearest) if args.nearest else tree.search(q, args.distance)
        for d, w in hits:
            print(f"{q}\t{d}\t{w}")
            printed = True
    return 0 if printed else 1


if __name__ == "__main__":
    sys.exit(main())
