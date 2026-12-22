#!/usr/bin/env python3
"""FM-index: search a text by its Burrows-Wheeler transform.

The index keeps the transform, a small table of counts every few positions, and
every `sample`-th entry of the suffix array. From that it can count and locate
occurrences of a pattern, and read any slice of the text back, without the
text itself.

    fmindex.py count FILE PATTERN
    fmindex.py locate FILE PATTERN
    fmindex.py extract FILE START END
    fmindex.py bwt FILE

FILE is read as bytes and PATTERN is encoded as UTF-8. Offsets are byte offsets.
"""

import argparse
import sys
from bisect import bisect_right

CHECKPOINT = 32  # counts are stored every this many positions of the transform


def suffix_array(symbols):
    """Sort the suffixes by doubling the length compared. O(n log^2 n)."""
    n = len(symbols)
    rank = list(symbols)
    order = list(range(n))
    k = 1
    while True:
        key = [(rank[i], rank[i + k] if i + k < n else -1) for i in range(n)]
        order.sort(key=key.__getitem__)
        new_rank = [0] * n
        for j in range(1, n):
            new_rank[order[j]] = new_rank[order[j - 1]] + (key[order[j]] != key[order[j - 1]])
        rank = new_rank
        if rank[order[-1]] == n - 1:
            return order
        k *= 2


class FMIndex:
    def __init__(self, text, sample=16):
        if sample < 1:
            raise ValueError("sample must be at least 1")
        text = bytes(text)
        self.length = len(text)
        self.sample = sample
        # Every byte becomes 1..256 so that 0 can be the end marker, which sorts first.
        symbols = [b + 1 for b in text] + [0]
        sa = suffix_array(symbols)
        self.bwt = [symbols[i - 1] for i in sa]  # i = 0 wraps to the marker, as it should
        self.end_row = self.bwt.index(0)

        counts = [0] * 258
        for s in symbols:
            counts[s + 1] += 1
        for s in range(1, 258):
            counts[s] += counts[s - 1]
        self.first = counts  # first[s] = rows that start with a symbol below s

        self.checkpoints = []
        running = [0] * 257
        for i, s in enumerate(self.bwt):
            if i % CHECKPOINT == 0:
                self.checkpoints.append(running[:])
            running[s] += 1
        self.checkpoints.append(running[:])

        # Rows whose text position is a multiple of `sample`, and the other way round.
        self.marked = {row: pos for row, pos in enumerate(sa) if pos % sample == 0}
        self.row_of = {pos: row for row, pos in self.marked.items()}
        self.row_of[self.length] = 0  # the suffix that is only the marker is row 0

    def __len__(self):
        return self.length

    def occ(self, symbol, i):
        """How many times symbol occurs in bwt[:i]."""
        block = i // CHECKPOINT
        total = self.checkpoints[block][symbol]
        for j in range(block * CHECKPOINT, i):
            total += self.bwt[j] == symbol
        return total

    def _range(self, pattern):
        """The rows (half-open) whose suffix starts with pattern."""
        lo, hi = 0, self.length + 1
        for byte in reversed(bytes(pattern)):
            s = byte + 1
            lo = self.first[s] + self.occ(s, lo)
            hi = self.first[s] + self.occ(s, hi)
            if lo >= hi:
                return 0, 0
        return lo, hi

    def count(self, pattern):
        lo, hi = self._range(pattern)
        return hi - lo

    def _position(self, row):
        steps = 0
        while row not in self.marked:
            s = self.bwt[row]
            row = self.first[s] + self.occ(s, row)  # the row of the suffix one place earlier
            steps += 1
        return self.marked[row] + steps

    def locate(self, pattern):
        """Sorted start offsets of every occurrence, overlapping ones included."""
        lo, hi = self._range(pattern)
        return sorted(self._position(row) for row in range(lo, hi))

    def extract(self, start, end):
        """The bytes text[start:end]."""
        if not 0 <= start <= end <= self.length:
            raise ValueError("start and end must satisfy 0 <= start <= end <= len")
        # Begin at the first marked position at or after `end`, then walk backwards.
        anchor = min(-(-end // self.sample) * self.sample, self.length)
        row = self.row_of[anchor]
        out = bytearray()
        for _ in range(anchor - start):
            s = self.bwt[row]
            out.append(s - 1)
            row = self.first[s] + self.occ(s, row)
        out.reverse()
        return bytes(out[: end - start])

    def transform(self):
        """The Burrows-Wheeler transform with the end marker written as None."""
        return [None if s == 0 else s - 1 for s in self.bwt]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="fmindex.py", description="Search a file with an FM-index.")
    parser.add_argument("command", choices=["count", "locate", "extract", "bwt"])
    parser.add_argument("file")
    parser.add_argument("args", nargs="*")
    parser.add_argument("--sample", type=int, default=16)
    options = parser.parse_args(argv)
    try:
        with open(options.file, "rb") as handle:
            text = handle.read()
        index = FMIndex(text, options.sample)
        want = {"count": 1, "locate": 1, "extract": 2, "bwt": 0}[options.command]
        if len(options.args) != want:
            parser.error(f"{options.command} takes {want} argument(s) after the file")
        if options.command == "count":
            print(index.count(options.args[0].encode("utf-8")))
        elif options.command == "locate":
            print("\n".join(map(str, index.locate(options.args[0].encode("utf-8")))))
        elif options.command == "extract":
            sys.stdout.buffer.write(index.extract(int(options.args[0]), int(options.args[1])) + b"\n")
        else:
            print(" ".join("$" if b is None else format(b, "02x") for b in index.transform()))
    except (OSError, ValueError) as error:
        print(f"fmindex.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
