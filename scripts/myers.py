#!/usr/bin/env python3
"""Bit-parallel edit distance and approximate string search (Myers 1999, Hyyro's form).

  levenshtein(a, b)             edit distance between two strings (or any sequences)
  within(a, b, k)               the distance if it is <= k, else None (stops early)
  search(pattern, text, k)      every end position j where some substring of text ending
                                at j is within k edits of pattern: [(j, distance), ...]
  best_matches(pattern, text)   the minimum distance and all end positions that reach it

The classic dynamic programme fills an m x n table. Here one column of the table
is kept as two bit vectors (which cells are +1 and which are -1 from the cell
above), so a whole column is updated with a handful of big-integer operations:
O(n * ceil(m / w)) with w the machine word, and Python's integers make the
pattern length unlimited. Edits are single insertions, deletions or substitutions.
Pure stdlib; the CLI looks for a pattern in the lines of a file."""

import argparse
import sys


def _peq(pattern):
    masks = {}
    for i, ch in enumerate(pattern):
        masks[ch] = masks.get(ch, 0) | (1 << i)
    return masks


def _columns(pattern, text, global_alignment):
    """Yield the score of the last row of the table after each text symbol.

    With global_alignment the first row counts insertions (edit distance between
    the whole strings); without it the first row is all zeros (a match may start
    anywhere in the text)."""
    m = len(pattern)
    masks = _peq(pattern)
    full = (1 << m) - 1
    high = 1 << (m - 1)
    pv, mv, score = full, 0, m
    for ch in text:
        eq = masks.get(ch, 0)
        xv = eq | mv
        xh = (((eq & pv) + pv) ^ pv) | eq
        ph = mv | (~(xh | pv) & full)
        mh = pv & xh
        if ph & high:
            score += 1
        elif mh & high:
            score -= 1
        ph = ((ph << 1) | 1) if global_alignment else (ph << 1)
        mh <<= 1
        ph &= full
        mh &= full
        pv = mh | (~(xv | ph) & full)
        mv = ph & xv
        yield score


def levenshtein(a, b):
    """Edit distance between a and b."""
    if len(a) < len(b):
        a, b = b, a  # the pattern (kept in the bit vectors) is the shorter one
    if not b:
        return len(a)
    score = len(b)
    for score in _columns(b, a, True):
        pass
    return score


def within(a, b, k):
    """The edit distance if it is at most k, otherwise None."""
    if k < 0:
        raise ValueError("k must be non-negative")
    if abs(len(a) - len(b)) > k:
        return None
    d = levenshtein(a, b)
    return d if d <= k else None


def search(pattern, text, k):
    """[(end, distance)] for every end index (1-based count of text symbols consumed)
    where a substring of text ending there is within k edits of pattern."""
    if k < 0:
        raise ValueError("k must be non-negative")
    if not pattern:
        return [(j, 0) for j in range(len(text) + 1)]
    out = []
    if len(pattern) <= k:  # an empty substring already matches at the start
        out.append((0, len(pattern)))
    for j, score in enumerate(_columns(pattern, text, False), 1):
        if score <= k:
            out.append((j, score))
    return out


def best_matches(pattern, text):
    """(minimum distance, [end positions]) over the whole text."""
    if not pattern:
        return 0, list(range(len(text) + 1))
    scores = [len(pattern)] + list(_columns(pattern, text, False))
    best = min(scores)
    return best, [j for j, s in enumerate(scores) if s == best]


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="myers.py",
        description="Edit distance, and fuzzy search of a pattern in the lines of a file.",
        epilog="Exit 0 on success (search: at least one match), 1 for no match or an unreadable file, 2 for usage errors.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("dist", help="edit distance between A and B")
    p.add_argument("a")
    p.add_argument("b")
    p = sub.add_parser("search", help="lines containing a substring within K edits of PATTERN")
    p.add_argument("pattern")
    p.add_argument("file", help="'-' reads stdin")
    p.add_argument("-k", type=int, default=1, help="allowed edits (default 1)")
    p.add_argument("-i", action="store_true", help="ignore case")
    args = ap.parse_args(argv)
    if args.cmd == "dist":
        print(levenshtein(args.a, args.b))
        return 0
    if args.k < 0:
        ap.error("-k must be non-negative")
    try:
        if args.file == "-":
            text = sys.stdin.buffer.read().decode("utf-8")
        else:
            with open(args.file, encoding="utf-8", newline="") as f:
                text = f.read()
    except OSError as err:
        print(f"myers: {err.strerror or err}", file=sys.stderr)
        return 1
    except UnicodeDecodeError as err:
        print(f"myers: not valid UTF-8: {err}", file=sys.stderr)
        return 1
    # Input is read as UTF-8, so write UTF-8 too whatever the console's code page is.
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    pattern = args.pattern.lower() if args.i else args.pattern
    found = False
    for number, line in enumerate(text.splitlines(), 1):
        hay = line.lower() if args.i else line
        best, ends = best_matches(pattern, hay)
        if best <= args.k:
            found = True
            print(f"{number}:{best}:{line}")
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
