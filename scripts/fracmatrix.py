#!/usr/bin/env python3
"""Exact linear algebra on matrices of fractions.

`Matrix` holds entries as `fractions.Fraction`, so row reduction, determinants,
inverses and linear systems come out exact: no rounding, no tolerance to tune.

  Matrix(rows)            from a list of lists of ints, Fractions or "3/4" strings
  m.rref()                (reduced row echelon form, pivot columns)
  m.rank(), m.det(), m.inverse(), m.transpose()
  m.solve(b)              one solution of m x = b (free variables set to 0)
  m.solve_all(b)          (particular solution, basis of the null space) or None
  m.nullspace()           basis of {x : m x = 0}
  +  -  *  @  **          arithmetic; ** takes an integer (negative uses the inverse)

The CLI reads a matrix from a file (one row per line, entries separated by
spaces or commas) and prints rank, determinant, inverse or the RREF. Pure stdlib."""

import argparse
import sys
from fractions import Fraction


def _frac(x):
    if isinstance(x, bool):
        raise TypeError(f"not a number: {x!r}")
    if isinstance(x, (int, Fraction)):
        return Fraction(x)
    if isinstance(x, str):
        try:
            return Fraction(x.strip())
        except (ValueError, ZeroDivisionError):
            raise ValueError(f"not a number: {x!r}") from None
    raise TypeError(f"entries must be int, Fraction or str, not {type(x).__name__} (floats are inexact)")


def _fmt(x):
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


class Matrix:
    def __init__(self, rows):
        rows = [list(r) for r in rows]
        if not rows or not rows[0]:
            raise ValueError("a matrix needs at least one row and one column")
        width = len(rows[0])
        if any(len(r) != width for r in rows):
            raise ValueError("all rows must have the same length")
        self.rows = [[_frac(x) for x in r] for r in rows]
        self.n_rows = len(rows)
        self.n_cols = width

    # -- construction and comparison -------------------------------------
    @classmethod
    def identity(cls, n):
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            raise ValueError("size must be a positive integer")
        return cls([[1 if i == j else 0 for j in range(n)] for i in range(n)])

    @property
    def shape(self):
        return (self.n_rows, self.n_cols)

    def __eq__(self, other):
        return isinstance(other, Matrix) and self.rows == other.rows

    def __hash__(self):
        return hash(tuple(tuple(r) for r in self.rows))

    def __repr__(self):
        return f"Matrix({[[_fmt(x) for x in r] for r in self.rows]})"

    def __str__(self):
        cells = [[_fmt(x) for x in r] for r in self.rows]
        widths = [max(len(r[j]) for r in cells) for j in range(self.n_cols)]
        return "\n".join(" ".join(c.rjust(w) for c, w in zip(r, widths)) for r in cells)

    def copy(self):
        return Matrix(self.rows)

    def transpose(self):
        return Matrix([[self.rows[i][j] for i in range(self.n_rows)] for j in range(self.n_cols)])

    # -- arithmetic ---------------------------------------------------------
    def _same_shape(self, other):
        if not isinstance(other, Matrix):
            return NotImplemented
        if self.shape != other.shape:
            raise ValueError(f"shape mismatch: {self.shape} vs {other.shape}")
        return other

    def __add__(self, other):
        other = self._same_shape(other)
        if other is NotImplemented:
            return other
        return Matrix([[a + b for a, b in zip(r, s)] for r, s in zip(self.rows, other.rows)])

    def __sub__(self, other):
        other = self._same_shape(other)
        if other is NotImplemented:
            return other
        return Matrix([[a - b for a, b in zip(r, s)] for r, s in zip(self.rows, other.rows)])

    def __neg__(self):
        return Matrix([[-a for a in r] for r in self.rows])

    def __mul__(self, other):
        if isinstance(other, Matrix):
            return self @ other
        try:
            k = _frac(other)
        except (TypeError, ValueError):
            return NotImplemented
        return Matrix([[a * k for a in r] for r in self.rows])

    __rmul__ = __mul__

    def __matmul__(self, other):
        if not isinstance(other, Matrix):
            return NotImplemented
        if self.n_cols != other.n_rows:
            raise ValueError(f"cannot multiply {self.shape} by {other.shape}")
        cols = list(zip(*other.rows))
        return Matrix([[sum(a * b for a, b in zip(r, c)) for c in cols] for r in self.rows])

    def __pow__(self, n):
        if not isinstance(n, int) or isinstance(n, bool):
            return NotImplemented
        self._need_square()
        base = self.inverse() if n < 0 else self
        n = abs(n)
        result = Matrix.identity(self.n_rows)
        while n:
            if n & 1:
                result = result @ base
            base = base @ base
            n >>= 1
        return result

    def _need_square(self):
        if self.n_rows != self.n_cols:
            raise ValueError(f"matrix must be square, got {self.shape}")

    # -- elimination ----------------------------------------------------------
    def rref(self):
        """(reduced row echelon form as a Matrix, list of pivot columns)."""
        a = [r[:] for r in self.rows]
        pivots = []
        row = 0
        for col in range(self.n_cols):
            if row == self.n_rows:
                break
            pivot = next((i for i in range(row, self.n_rows) if a[i][col] != 0), None)
            if pivot is None:
                continue
            a[row], a[pivot] = a[pivot], a[row]
            inv = 1 / a[row][col]
            a[row] = [x * inv for x in a[row]]
            for i in range(self.n_rows):
                if i != row and a[i][col] != 0:
                    f = a[i][col]
                    a[i] = [x - f * y for x, y in zip(a[i], a[row])]
            pivots.append(col)
            row += 1
        return Matrix(a), pivots

    def rank(self):
        return len(self.rref()[1])

    def det(self):
        """Determinant by fraction-exact elimination, O(n^3)."""
        self._need_square()
        a = [r[:] for r in self.rows]
        n = self.n_rows
        det = Fraction(1)
        for col in range(n):
            pivot = next((i for i in range(col, n) if a[i][col] != 0), None)
            if pivot is None:
                return Fraction(0)
            if pivot != col:
                a[col], a[pivot] = a[pivot], a[col]
                det = -det
            det *= a[col][col]
            for i in range(col + 1, n):
                if a[i][col] != 0:
                    f = a[i][col] / a[col][col]
                    a[i] = [x - f * y for x, y in zip(a[i], a[col])]
        return det

    def inverse(self):
        """The inverse; ValueError if the matrix is singular."""
        self._need_square()
        n = self.n_rows
        aug = Matrix([r + [1 if i == j else 0 for j in range(n)] for i, r in enumerate(self.rows)])
        reduced, pivots = aug.rref()
        if pivots[:n] != list(range(n)):
            raise ValueError("matrix is singular")
        return Matrix([r[n:] for r in reduced.rows])

    def nullspace(self):
        """A basis (list of column vectors as lists) of {x : self x = 0}."""
        reduced, pivots = self.rref()
        free = [c for c in range(self.n_cols) if c not in pivots]
        basis = []
        for f in free:
            v = [Fraction(0)] * self.n_cols
            v[f] = Fraction(1)
            for r, p in enumerate(pivots):
                v[p] = -reduced.rows[r][f]
            basis.append(v)
        return basis

    def solve_all(self, b):
        """(particular solution, null-space basis) for self x = b, or None if inconsistent."""
        b = [_frac(x) for x in b]
        if len(b) != self.n_rows:
            raise ValueError(f"b has {len(b)} entries, expected {self.n_rows}")
        aug = Matrix([r + [bi] for r, bi in zip(self.rows, b)])
        reduced, pivots = aug.rref()
        if self.n_cols in pivots:
            return None
        x = [Fraction(0)] * self.n_cols
        for r, p in enumerate(pivots):
            x[p] = reduced.rows[r][self.n_cols]
        return x, self.nullspace()

    def solve(self, b):
        """One solution of self x = b (free variables 0); ValueError if there is none."""
        found = self.solve_all(b)
        if found is None:
            raise ValueError("the system has no solution")
        return found[0]


def read_matrix(text):
    rows = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            rows.append(line.replace(",", " ").split())
    return Matrix(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="fracmatrix.py",
        description="Exact linear algebra on a matrix read from FILE (one row per line; '-' is stdin).",
        epilog="Exit 0 on success, 1 for bad input or a singular matrix, 2 for usage errors.",
    )
    ap.add_argument("op", choices=["show", "rank", "det", "inverse", "rref", "solve", "nullspace"])
    ap.add_argument("file")
    ap.add_argument("b", nargs="?", help="right-hand side for solve, e.g. 1,2,3")
    args = ap.parse_args(argv)
    try:
        if args.file == "-":
            text = sys.stdin.buffer.read().decode("utf-8")
        else:
            with open(args.file, encoding="utf-8", newline="") as f:
                text = f.read()
        m = read_matrix(text)
        if args.op == "solve":
            if args.b is None:
                ap.error("solve needs a right-hand side")
            found = m.solve_all(args.b.replace(",", " ").split())
            if found is None:
                print("fracmatrix: the system has no solution", file=sys.stderr)
                return 1
            x, null = found
            print("x = " + " ".join(_fmt(v) for v in x))
            for v in null:
                print("+ t * (" + " ".join(_fmt(c) for c in v) + ")")
        elif args.b is not None:
            ap.error("only solve takes a right-hand side")
        elif args.op == "show":
            print(m)
        elif args.op == "rank":
            print(m.rank())
        elif args.op == "det":
            print(_fmt(m.det()))
        elif args.op == "inverse":
            print(m.inverse())
        elif args.op == "rref":
            reduced, pivots = m.rref()
            print(reduced)
            print("pivots: " + (" ".join(map(str, pivots)) or "none"))
        else:
            basis = m.nullspace()
            if not basis:
                print("trivial (only the zero vector)")
            for v in basis:
                print(" ".join(_fmt(c) for c in v))
    except OSError as err:
        print(f"fracmatrix: {err.strerror or err}", file=sys.stderr)
        return 1
    except (ValueError, TypeError, UnicodeDecodeError) as err:
        print(f"fracmatrix: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
