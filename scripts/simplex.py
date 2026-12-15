#!/usr/bin/env python3
"""Linear programming with the two-phase simplex method, in exact arithmetic.

  solve(c, constraints, maximize=True)

maximises (or minimises) c . x over x >= 0 subject to constraints, each a
(coefficients, op, rhs) triple with op one of "<=", ">=", "=". The result is a
Result(status, value, x) with status "optimal", "infeasible" or "unbounded".

Everything is a fractions.Fraction, so there is no tolerance to tune: a pivot
is zero or it is not. Entering and leaving variables follow Bland's rule (the
lowest index wins every tie), which cannot cycle; the price is that it is not
the fastest rule. Phase 1 finds a feasible start with artificial variables.
Pure stdlib. The CLI reads a small text format (see parse_lp)."""

import argparse
import re
import sys
from collections import namedtuple
from fractions import Fraction

Result = namedtuple("Result", "status value x")

OPS = ("<=", ">=", "=")


def _frac(v):
    if isinstance(v, bool) or isinstance(v, float):
        raise TypeError(f"use int, Fraction or str, not {type(v).__name__}")
    return Fraction(v)


class _Tableau:
    """Rows of [coefficients..., rhs] and the index of the basic variable of each row."""

    def __init__(self, rows, basis, ncols):
        self.rows = rows
        self.basis = basis
        self.ncols = ncols

    def pivot(self, r, c):
        row = self.rows[r]
        p = row[c]
        row[:] = [v / p for v in row]
        for i, other in enumerate(self.rows):
            if i != r and other[c] != 0:
                f = other[c]
                other[:] = [a - f * b for a, b in zip(other, row)]
        self.basis[r] = c

    def reduced_costs(self, cost):
        """cost[j] - sum over rows of cost[basis] * a_rj, and the objective value (minimisation)."""
        rc = list(cost)
        value = Fraction(0)
        for row, b in zip(self.rows, self.basis):
            cb = cost[b]
            if cb != 0:
                rc = [a - cb * v for a, v in zip(rc, row[:-1])]
                value += cb * row[-1]
        return rc, value

    def run(self, cost, allowed):
        """Minimise cost . x over the current basis. Returns "optimal" or "unbounded"."""
        while True:
            rc, _ = self.reduced_costs(cost)
            enter = next((j for j in range(self.ncols) if j in allowed and rc[j] < 0), None)
            if enter is None:
                return "optimal"
            best = None
            for i, row in enumerate(self.rows):
                if row[enter] > 0:
                    ratio = row[-1] / row[enter]
                    key = (ratio, self.basis[i])
                    if best is None or key < best[0]:
                        best = (key, i)
            if best is None:
                return "unbounded"
            self.pivot(best[1], enter)


def solve(c, constraints, maximize=True):
    """See the module docstring."""
    c = [_frac(v) for v in c]
    n = len(c)
    rows = []
    for coeffs, op, rhs in constraints:
        if op not in OPS:
            raise ValueError(f"bad operator {op!r}; use one of {OPS}")
        coeffs = [_frac(v) for v in coeffs]
        if len(coeffs) != n:
            raise ValueError(f"constraint has {len(coeffs)} coefficients, expected {n}")
        rhs = _frac(rhs)
        if rhs < 0:  # keep every right-hand side non-negative
            coeffs, rhs = [-v for v in coeffs], -rhs
            op = {"<=": ">=", ">=": "<=", "=": "="}[op]
        rows.append((coeffs, op, rhs))

    m = len(rows)
    n_slack = sum(1 for _, op, _ in rows if op != "=")
    n_art = sum(1 for _, op, _ in rows if op != "<=")
    ncols = n + n_slack + n_art
    first_art = n + n_slack
    table, basis = [], []
    slack_at, art_at = n, first_art
    for coeffs, op, rhs in rows:
        row = list(coeffs) + [Fraction(0)] * (ncols - n) + [rhs]
        if op == "<=":
            row[slack_at] = Fraction(1)
            basis.append(slack_at)
            slack_at += 1
        elif op == ">=":
            row[slack_at] = Fraction(-1)
            slack_at += 1
            row[art_at] = Fraction(1)
            basis.append(art_at)
            art_at += 1
        else:
            row[art_at] = Fraction(1)
            basis.append(art_at)
            art_at += 1
        table.append(row)
    t = _Tableau(table, basis, ncols)

    if n_art:
        phase1 = [Fraction(0)] * first_art + [Fraction(1)] * n_art
        t.run(phase1, set(range(ncols)))
        _, infeasibility = t.reduced_costs(phase1)
        if infeasibility != 0:
            return Result("infeasible", None, None)
        # Artificials still in the basis sit at zero; pivot them out, or drop a redundant row.
        i = 0
        while i < len(t.rows):
            if t.basis[i] >= first_art:
                col = next((j for j in range(first_art) if t.rows[i][j] != 0), None)
                if col is None:
                    del t.rows[i]
                    del t.basis[i]
                    continue
                t.pivot(i, col)
            i += 1

    sign = -1 if maximize else 1
    cost = [sign * v for v in c] + [Fraction(0)] * (ncols - n)
    status = t.run(cost, set(range(first_art)))
    if status == "unbounded":
        return Result("unbounded", None, None)
    x = [Fraction(0)] * n
    for row, b in zip(t.rows, t.basis):
        if b < n:
            x[b] = row[-1]
    return Result("optimal", sum(a * b for a, b in zip(c, x)), x)


# ---------- text format ----------

_TERM = re.compile(r"\s*([+-]?)\s*(\d+(?:\.\d+)?(?:/\d+)?)?\s*\*?\s*([A-Za-z_]\w*)?\s*")


def _parse_expr(text, names, line_no):
    """Parse 'a x + 3/2 y - z' into {name: Fraction}; registers new names in order."""
    coeffs = {}
    pos = 0
    text = text.strip()
    if not text:
        raise ValueError(f"line {line_no}: empty expression")
    while pos < len(text):
        m = _TERM.match(text, pos)
        if not m or m.end() == pos or (m.group(2) is None and m.group(3) is None):
            raise ValueError(f"line {line_no}: cannot read {text[pos:]!r}")
        sign, num, name = m.groups()
        if name is None:
            raise ValueError(f"line {line_no}: constants are not allowed on the left side ({text[pos:]!r})")
        value = Fraction(num) if num is not None else Fraction(1)
        if sign == "-":
            value = -value
        if name not in names:
            names.append(name)
        coeffs[name] = coeffs.get(name, Fraction(0)) + value
        pos = m.end()
        if pos < len(text) and text[pos] not in "+-":
            raise ValueError(f"line {line_no}: expected + or - before {text[pos:]!r}")
    return coeffs


def parse_lp(text):
    """Parse the CLI format. Returns (names, c, constraints, maximize).

        max: 3 x + 2 y          # or "min:"; '#' starts a comment
        x + y <= 4
        x + 3 y <= 6
        x - y >= -1/2

    Variables are non-negative. Coefficients may be integers, decimals or fractions."""
    names, objective, cons, maximize = [], None, [], None
    for line_no, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if objective is None:
            m = re.match(r"(max|min)(?:imi[sz]e)?\s*:\s*(.*)$", line, re.I)
            if not m:
                raise ValueError(f"line {line_no}: the first statement must be 'max: ...' or 'min: ...'")
            maximize = m.group(1).lower() == "max"
            objective = _parse_expr(m.group(2), names, line_no)
            continue
        m = re.match(r"(.*?)(<=|>=|=)\s*(-?\d+(?:\.\d+)?(?:/\d+)?)\s*$", line)
        if not m:
            raise ValueError(f"line {line_no}: expected 'expression <=|>=|= number'")
        cons.append((_parse_expr(m.group(1), names, line_no), m.group(2), Fraction(m.group(3))))
    if objective is None:
        raise ValueError("no objective found")
    c = [objective.get(nm, Fraction(0)) for nm in names]
    rows = [([co.get(nm, Fraction(0)) for nm in names], op, rhs) for co, op, rhs in cons]
    return names, c, rows, maximize


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="simplex.py",
        description="Solve a linear program exactly (two-phase simplex, Bland's rule).",
        epilog="Exit 0 optimal, 1 infeasible or unbounded, 2 for bad input or usage.",
    )
    ap.add_argument("file", help="LP file, '-' reads stdin")
    args = ap.parse_args(argv)
    try:
        if args.file == "-":
            text = sys.stdin.buffer.read().decode("utf-8")
        else:
            with open(args.file, encoding="utf-8") as f:
                text = f.read()
        names, c, rows, maximize = parse_lp(text)
    except OSError as err:
        print(f"simplex: {err.strerror or err}", file=sys.stderr)
        return 2
    except (ValueError, UnicodeDecodeError) as err:
        print(f"simplex: {err}", file=sys.stderr)
        return 2
    res = solve(c, rows, maximize)
    print(f"status: {res.status}")
    if res.status != "optimal":
        return 1
    print(f"objective: {res.value}")
    for nm, v in zip(names, res.x):
        print(f"{nm} = {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
