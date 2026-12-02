#!/usr/bin/env python3
"""Aho-Corasick: search for many patterns in one pass over the text.

Build an automaton from the patterns once (a trie plus "failure" links that say
where to fall back to after a mismatch), then scan a text in time proportional
to its length plus the number of matches, however many patterns there are.

  AhoCorasick(patterns)
    .search(text)        every match as (start, end, pattern), by end position
    .leftmost_longest(text)  non-overlapping matches: earliest start wins,
                         longest first on ties (what a "replace all" wants)
    .replace(text, f)    replace those matches with f(pattern)

`start`/`end` are string indices with `end` exclusive. Overlapping and nested
matches are all reported by `search`. Empty patterns are rejected. The CLI
prints matches for a file of patterns (one per line). Pure stdlib."""

import argparse
import sys
from collections import deque


class AhoCorasick:
    def __init__(self, patterns):
        patterns = list(patterns)
        for p in patterns:
            if not isinstance(p, str):
                raise TypeError(f"patterns must be str, got {type(p).__name__}")
            if p == "":
                raise ValueError("empty patterns are not allowed")
        self.patterns = list(dict.fromkeys(patterns))  # drop duplicates, keep order
        # Node 0 is the root. goto[n] maps a character to a child node.
        self._goto = [{}]
        self._fail = [0]
        self._out = [None]  # pattern ending exactly at this node, if any
        self._dict = [0]  # nearest proper-suffix node that ends a pattern (0 = none)
        for p in self.patterns:
            node = 0
            for ch in p:
                nxt = self._goto[node].get(ch)
                if nxt is None:
                    nxt = len(self._goto)
                    self._goto.append({})
                    self._fail.append(0)
                    self._out.append(None)
                    self._dict.append(0)
                    self._goto[node][ch] = nxt
                node = nxt
            self._out[node] = p
        self._link()

    def _link(self):
        # Breadth first, so a node's failure target (always shallower) is finished first.
        queue = deque()
        for child in self._goto[0].values():
            queue.append(child)  # depth-1 nodes fail to the root
        while queue:
            node = queue.popleft()
            for ch, child in self._goto[node].items():
                f = self._fail[node]
                while f and ch not in self._goto[f]:
                    f = self._fail[f]
                target = self._goto[f].get(ch, 0)
                self._fail[child] = target if target != child else 0
                f = self._fail[child]
                self._dict[child] = f if self._out[f] is not None else self._dict[f]
                queue.append(child)

    def search(self, text):
        """Yield (start, end, pattern) for every occurrence, ordered by `end`.

        Where several patterns end at the same place, the longest comes first."""
        node = 0
        goto, fail, out, dct = self._goto, self._fail, self._out, self._dict
        for i, ch in enumerate(text):
            while node and ch not in goto[node]:
                node = fail[node]
            node = goto[node].get(ch, 0)
            hit = node if out[node] is not None else dct[node]
            while hit:
                p = out[hit]
                yield i + 1 - len(p), i + 1, p
                hit = dct[hit]

    def leftmost_longest(self, text):
        """Non-overlapping matches, taking the earliest start and, on a tie, the longest."""
        matches = sorted(self.search(text), key=lambda m: (m[0], -(m[1] - m[0])))
        result = []
        last_end = 0
        for start, end, p in matches:
            if start >= last_end:
                result.append((start, end, p))
                last_end = end
        return result

    def replace(self, text, replacement):
        """Replace each leftmost-longest match with `replacement(pattern)` (a callable or a dict)."""
        fn = replacement if callable(replacement) else replacement.__getitem__
        pieces = []
        pos = 0
        for start, end, p in self.leftmost_longest(text):
            pieces.append(text[pos:start])
            pieces.append(fn(p))
            pos = end
        pieces.append(text[pos:])
        return "".join(pieces)


def _read(name):
    # UTF-8, no newline translation, so offsets are the same on every platform.
    if name == "-":
        return sys.stdin.buffer.read().decode("utf-8")
    with open(name, encoding="utf-8", newline="") as f:
        return f.read()


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="ahocorasick.py",
        description="Find every occurrence of the patterns in PATTERNS (one per line) in FILE.",
        epilog="Exit 0 if there was at least one match, 1 if none, 2 for a usage or read error.",
    )
    ap.add_argument("patterns", help="file with one pattern per line (blank lines ignored)")
    ap.add_argument("file", nargs="?", default="-", help="text to search (default: stdin)")
    ap.add_argument("--longest", action="store_true", help="only non-overlapping leftmost-longest matches")
    ap.add_argument("--count", action="store_true", help="print how many matches each pattern has")
    args = ap.parse_args(argv)
    try:
        pats = [ln.rstrip("\r\n") for ln in _read(args.patterns).splitlines()]
        pats = [p for p in pats if p]
        if not pats:
            print("ahocorasick: no patterns", file=sys.stderr)
            return 2
        ac = AhoCorasick(pats)
        text = _read(args.file)
    except (OSError, UnicodeDecodeError) as err:
        print(f"ahocorasick: {getattr(err, 'strerror', None) or err}", file=sys.stderr)
        return 2
    matches = ac.leftmost_longest(text) if args.longest else sorted(ac.search(text))
    if args.count:
        counts = {p: 0 for p in ac.patterns}
        for _, _, p in matches:
            counts[p] += 1
        for p, n in counts.items():
            print(f"{n}\t{p}")
    else:
        for start, end, p in matches:
            print(f"{start}\t{end}\t{p}")
    return 0 if matches else 1


if __name__ == "__main__":
    sys.exit(main())
