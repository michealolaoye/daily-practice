#!/usr/bin/env python3
"""Suffix array with LCP, for substring search and repeat finding.

`SuffixArray(text)` sorts every suffix of `text` (prefix doubling, O(n log^2 n))
and builds the LCP array with Kasai's algorithm (O(n)). On top of that:

  find(pattern)         every start offset of `pattern`, in text order
  count(pattern)        how many times it occurs (overlaps count)
  longest_repeat()      the longest substring that occurs at least twice
  distinct_substrings() the number of different non-empty substrings
  longest_common_substring(a, b)  the longest substring shared by two texts

Offsets are 0-based string indices. The CLI wraps these for files. Pure stdlib."""

import argparse
import sys


def build_suffix_array(seq):
    """Indices of the suffixes of `seq` (a list of ints) in sorted order."""
    n = len(seq)
    if n == 0:
        return []
    rank = list(seq)
    sa = list(range(n))
    k = 1
    while True:
        # Sort by (rank of first k items, rank of next k items); -1 sorts a
        # suffix that has run out before everything else, as a shorter suffix should.
        def key(i, rank=rank, k=k):
            return (rank[i], rank[i + k] if i + k < n else -1)

        sa.sort(key=key)
        new_rank = [0] * n
        for pos in range(1, n):
            new_rank[sa[pos]] = new_rank[sa[pos - 1]] + (key(sa[pos]) != key(sa[pos - 1]))
        rank = new_rank
        if rank[sa[-1]] == n - 1:  # every suffix has its own rank
            return sa
        k *= 2


def build_lcp(seq, sa):
    """lcp[i] = common prefix length of suffixes sa[i-1] and sa[i]; lcp[0] = 0."""
    n = len(seq)
    rank = [0] * n
    for pos, start in enumerate(sa):
        rank[start] = pos
    lcp = [0] * n
    h = 0
    for i in range(n):
        if rank[i] > 0:
            j = sa[rank[i] - 1]
            while i + h < n and j + h < n and seq[i + h] == seq[j + h]:
                h += 1
            lcp[rank[i]] = h
            if h:
                h -= 1
        else:
            h = 0
    return lcp


class SuffixArray:
    def __init__(self, text):
        if not isinstance(text, str):
            raise TypeError("text must be a str")
        self.text = text
        self._seq = [ord(c) for c in text]
        self.sa = build_suffix_array(self._seq)
        self.lcp = build_lcp(self._seq, self.sa)

    def __len__(self):
        return len(self.text)

    def _range(self, pattern):
        """Half-open range [lo, hi) of positions in `sa` whose suffix starts with `pattern`."""
        text, sa, m = self.text, self.sa, len(pattern)

        def first(pred):
            # Smallest position whose m-character prefix satisfies `pred`; the
            # prefixes are sorted, so `pred` flips from False to True once.
            lo, hi = 0, len(sa)
            while lo < hi:
                mid = (lo + hi) // 2
                if pred(text[sa[mid] : sa[mid] + m]):
                    hi = mid
                else:
                    lo = mid + 1
            return lo

        return first(lambda prefix: prefix >= pattern), first(lambda prefix: prefix > pattern)

    def count(self, pattern):
        if not pattern:
            return 0
        lo, hi = self._range(pattern)
        return hi - lo

    def find(self, pattern):
        """Start offsets of every occurrence, in increasing order. An empty pattern matches nowhere."""
        if not pattern:
            return []
        lo, hi = self._range(pattern)
        return sorted(self.sa[lo:hi])

    def longest_repeat(self):
        """(substring, offsets) for the longest substring occurring at least twice, or ("", []).

        Ties go to the one that appears first in the sorted order of suffixes."""
        if len(self.text) < 2:
            return "", []
        best = max(range(len(self.lcp)), key=lambda i: self.lcp[i])
        length = self.lcp[best]
        if length == 0:
            return "", []
        start = self.sa[best]
        return self.text[start : start + length], self.find(self.text[start : start + length])

    def distinct_substrings(self):
        n = len(self.text)
        return n * (n + 1) // 2 - sum(self.lcp)


def longest_common_substring(a, b):
    """The longest substring of both `a` and `b` (the leftmost in `a` on ties), or ""."""
    if not a or not b:
        return ""
    # A separator below every character joins them, so no match can span it.
    seq = [ord(c) for c in a] + [-1] + [ord(c) for c in b]
    sa = build_suffix_array(seq)
    lcp = build_lcp(seq, sa)
    split = len(a)
    best_len, best_start = 0, 0
    for i in range(1, len(sa)):
        p, q = sa[i - 1], sa[i]
        if (p < split) != (q < split) and p != split and q != split:
            length = lcp[i]
            start = min(p, q)  # the one that lies in `a`
            if length > best_len or (length == best_len and length and start < best_start):
                best_len, best_start = length, start
    return a[best_start : best_start + best_len]


def _read(name):
    # Always UTF-8 and no newline translation, so offsets don't depend on the
    # platform (stdin would otherwise use the locale encoding).
    if name == "-":
        return sys.stdin.buffer.read().decode("utf-8")
    with open(name, encoding="utf-8", newline="") as f:
        return f.read()


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="suffixarray.py",
        description="Substring search and repeat finding with a suffix array.",
        epilog="Exit 0 on success (even with no matches), 1 for an unreadable file, 2 for a usage error.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("find", help="print the offsets of PATTERN in FILE")
    p.add_argument("pattern")
    p.add_argument("file", nargs="?", default="-")
    p = sub.add_parser("repeat", help="print the longest repeated substring of FILE")
    p.add_argument("file", nargs="?", default="-")
    p = sub.add_parser("distinct", help="print the number of distinct substrings of FILE")
    p.add_argument("file", nargs="?", default="-")
    p = sub.add_parser("common", help="print the longest substring shared by two files")
    p.add_argument("file_a")
    p.add_argument("file_b")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "find":
            sa = SuffixArray(_read(args.file))
            for off in sa.find(args.pattern):
                print(off)
        elif args.cmd == "repeat":
            sub_str, offsets = SuffixArray(_read(args.file)).longest_repeat()
            print(repr(sub_str))
            print("offsets:", " ".join(map(str, offsets)))
        elif args.cmd == "distinct":
            print(SuffixArray(_read(args.file)).distinct_substrings())
        else:
            if args.file_a == "-" and args.file_b == "-":
                ap.error("stdin can only be used once")
            print(repr(longest_common_substring(_read(args.file_a), _read(args.file_b))))
    except OSError as err:
        print(f"suffixarray: {err.strerror or err}", file=sys.stderr)
        return 1
    except UnicodeDecodeError as err:
        print(f"suffixarray: not valid UTF-8 ({err.reason})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
