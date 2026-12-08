import itertools
import os
import random
import subprocess
import sys
import unittest
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "simplex.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from simplex import parse_lp, solve  # noqa: E402


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), p.stderr.decode()


# ---------- an independent reference: enumerate the vertices ----------

def solve_square(a, b):
    """Solve a x = b exactly; None if singular."""
    n = len(a)
    m = [[F(v) for v in row] + [F(rhs)] for row, rhs in zip(a, b)]
    for col in range(n):
        piv = next((r for r in range(col, n) if m[r][col] != 0), None)
        if piv is None:
            return None
        m[col], m[piv] = m[piv], m[col]
        p = m[col][col]
        m[col] = [v / p for v in m[col]]
        for r in range(n):
            if r != col and m[r][col] != 0:
                f = m[r][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    return [m[r][n] for r in range(n)]


def brute_force(c, constraints, maximize):
    """Best value over the vertices of the (bounded) feasible region, or None if it is empty."""
    n = len(c)
    ineq = []  # (coeffs, rhs) meaning coeffs . x <= rhs
    for coeffs, op, rhs in constraints:
        if op in ("<=", "="):
            ineq.append(([F(v) for v in coeffs], F(rhs)))
        if op in (">=", "="):
            ineq.append(([-F(v) for v in coeffs], -F(rhs)))
    for j in range(n):
        ineq.append(([F(-1) if k == j else F(0) for k in range(n)], F(0)))
    best = None
    for subset in itertools.combinations(range(len(ineq)), n):
        x = solve_square([ineq[i][0] for i in subset], [ineq[i][1] for i in subset])
        if x is None:
            continue
        if all(sum(a * v for a, v in zip(co, x)) <= rhs for co, rhs in ineq):
            val = sum(F(a) * v for a, v in zip(c, x))
            if best is None or (val > best if maximize else val < best):
                best = val
    return best


def feasible(x, constraints):
    if any(v < 0 for v in x):
        return False
    for coeffs, op, rhs in constraints:
        lhs = sum(F(a) * v for a, v in zip(coeffs, x))
        if (op == "<=" and lhs > rhs) or (op == ">=" and lhs < rhs) or (op == "=" and lhs != rhs):
            return False
    return True


def random_lp(rng, bounded=True):
    n = rng.randint(1, 4)
    m = rng.randint(0, 5)
    c = [rng.randint(-5, 5) for _ in range(n)]
    cons = []
    for _ in range(m):
        coeffs = [rng.randint(-4, 6) for _ in range(n)]
        op = rng.choice(["<=", "<=", ">=", "="])
        cons.append((coeffs, op, rng.randint(-6, 12)))
    if bounded:
        cons.append(([1] * n, "<=", 20))
    return c, cons, rng.random() < 0.5


class KnownProblems(unittest.TestCase):
    def test_textbook(self):
        # max 3x + 2y, x + y <= 4, x + 3y <= 6
        r = solve([3, 2], [([1, 1], "<=", 4), ([1, 3], "<=", 6)])
        self.assertEqual((r.status, r.value, r.x), ("optimal", 12, [4, 0]))
        # max 5x + 4y; 6x + 4y <= 24; x + 2y <= 6; -x + y <= 1; y <= 2
        r = solve([5, 4], [([6, 4], "<=", 24), ([1, 2], "<=", 6), ([-1, 1], "<=", 1), ([0, 1], "<=", 2)])
        self.assertEqual((r.value, r.x), (21, [3, F(3, 2)]))

    def test_minimise_with_greater_equal_rows(self):
        # the diet problem: min 2x + 3y, x + 2y >= 4, 3x + y >= 6
        r = solve([2, 3], [([1, 2], ">=", 4), ([3, 1], ">=", 6)], maximize=False)
        self.assertEqual((r.status, r.value, r.x), ("optimal", F(34, 5), [F(8, 5), F(6, 5)]))

    def test_equality_constraints(self):
        r = solve([1, 1], [([1, 1], "=", 3), ([1, 0], ">=", 1)], maximize=False)
        self.assertEqual((r.value, sum(r.x)), (3, 3))
        r = solve([1, 2, 3], [([1, 1, 1], "=", 6), ([0, 1, -1], "=", 1)])
        self.assertEqual(r.status, "optimal")
        self.assertEqual(r.x[0] + r.x[1] + r.x[2], 6)
        self.assertEqual(r.x[1] - r.x[2], 1)

    def test_negative_right_hand_sides(self):
        # x - y <= -2 means y >= x + 2
        r = solve([1, 1], [([1, -1], "<=", -2), ([1, 1], "<=", 10)])
        self.assertEqual((r.value, r.x), (10, [4, 6]))
        r = solve([1, 1], [([-1, -1], ">=", -10), ([-1, 1], ">=", 2)])
        self.assertEqual(r.value, 10)

    def test_infeasible(self):
        self.assertEqual(solve([1, 1], [([1, 1], ">=", 2), ([1, 1], "<=", 1)]).status, "infeasible")
        self.assertEqual(solve([1], [([1], "=", 2), ([1], "=", 3)]).status, "infeasible")
        self.assertEqual(solve([1], [([1], "<=", -1)]).status, "infeasible")

    def test_unbounded(self):
        self.assertEqual(solve([1, 0], [([1, -1], "<=", 1)]).status, "unbounded")
        self.assertEqual(solve([1], []).status, "unbounded")

    def test_no_constraints(self):
        self.assertEqual(solve([-1, -2], []).value, 0)  # max of negatives at the origin
        self.assertEqual(solve([1, 2], [], maximize=False).value, 0)
        self.assertEqual(solve([-1], [], maximize=False).status, "unbounded")

    def test_answers_are_exact_fractions(self):
        r = solve([1, 1], [([3, 1], "<=", 1), ([1, 3], "<=", 1)])
        self.assertEqual((r.value, r.x), (F(1, 2), [F(1, 4), F(1, 4)]))
        r = solve([1], [([3], "<=", 1)])
        self.assertEqual(r.x, [F(1, 3)])
        self.assertTrue(all(isinstance(v, F) for v in r.x))
        self.assertEqual(solve(["1/3", "0.5"], [([1, 1], "<=", "7/2")]).value, F(7, 4))

    def test_scaling_the_problem_scales_the_answer(self):
        rng = random.Random(1)
        for _ in range(100):
            c, cons, mx = random_lp(rng)
            base = solve(c, cons, mx)
            k = rng.randint(2, 5)
            scaled = solve([k * v for v in c], [([k * a for a in co], op, k * rhs) for co, op, rhs in cons], mx)
            self.assertEqual(base.status, scaled.status)
            if base.status == "optimal":
                self.assertEqual(scaled.value, k * base.value)


class HardCases(unittest.TestCase):
    def test_beales_cycling_example(self):
        # Dantzig's largest-coefficient rule cycles forever on this one; Bland's rule does not.
        c = [F(3, 4), -20, F(1, 2), -6]
        cons = [([F(1, 4), -8, -1, 9], "<=", 0), ([F(1, 2), -12, F(-1, 2), 3], "<=", 0), ([0, 0, 1, 0], "<=", 1)]
        r = solve(c, cons)
        self.assertEqual((r.status, r.value), ("optimal", F(5, 4)))
        self.assertEqual(brute_force(c, cons + [([1, 1, 1, 1], "<=", 100)], True), F(5, 4))  # vertex enumeration agrees
        self.assertTrue(feasible(r.x, cons))

    def test_klee_minty_cube(self):
        n = 8
        c = [2 ** (n - 1 - j) for j in range(n)]
        cons = []
        for j in range(n):
            coeffs = [2 ** (j - i + 1) if i < j else (1 if i == j else 0) for i in range(n)]
            cons.append((coeffs, "<=", 5 ** (j + 1)))
        r = solve(c, cons)
        self.assertEqual((r.status, r.value), ("optimal", 5 ** n))
        self.assertEqual(r.x, [0] * (n - 1) + [5 ** n])

    def test_redundant_and_duplicate_equalities(self):
        cons = [([1, 1], "=", 4), ([2, 2], "=", 8), ([1, 1], "=", 4), ([1, 0], "<=", 3)]
        r = solve([1, 2], cons)
        self.assertEqual((r.status, r.value, r.x), ("optimal", 8, [0, 4]))
        self.assertEqual(solve([1, 2], cons + [([1, 1], "=", 5)]).status, "infeasible")

    def test_degenerate_vertex(self):
        # three constraints meet at (1, 1)
        r = solve([1, 1], [([1, 0], "<=", 1), ([0, 1], "<=", 1), ([1, 1], "<=", 2)])
        self.assertEqual((r.value, r.x), (2, [1, 1]))

    def test_all_zero_objective_returns_a_feasible_point(self):
        cons = [([1, 1], "=", 3), ([1, -1], ">=", -1)]
        r = solve([0, 0], cons)
        self.assertEqual((r.status, r.value), ("optimal", 0))
        self.assertTrue(feasible(r.x, cons))

    def test_a_transportation_problem(self):
        # 2 sources x 3 sinks, balanced (so one equality is redundant), minimise cost
        cost = [[8, 6, 10], [9, 12, 13]]
        supply, demand = [20, 30], [10, 25, 15]
        c = [cost[i][j] for i in range(2) for j in range(3)]
        cons = [([1 if k // 3 == i else 0 for k in range(6)], "=", supply[i]) for i in range(2)]
        cons += [([1 if k % 3 == j else 0 for k in range(6)], "=", demand[j]) for j in range(3)]
        r = solve(c, cons, maximize=False)
        self.assertEqual(r.status, "optimal")
        self.assertTrue(feasible(r.x, cons))
        self.assertEqual(r.value, brute_force(c, cons, False))
        self.assertTrue(all(v.denominator == 1 for v in r.x))  # transportation vertices are integral


class AgainstReferences(unittest.TestCase):
    def test_vertex_enumeration_on_random_problems(self):
        rng = random.Random(2)
        counts = {"optimal": 0, "infeasible": 0}
        for _ in range(600):
            c, cons, mx = random_lp(rng)
            expect = brute_force(c, cons, mx)
            got = solve(c, cons, mx)
            if expect is None:
                self.assertEqual(got.status, "infeasible", (c, cons, mx))
                counts["infeasible"] += 1
            else:
                self.assertEqual(got.status, "optimal", (c, cons, mx))
                self.assertEqual(got.value, expect, (c, cons, mx))
                self.assertTrue(feasible(got.x, cons), (c, cons, mx))
                self.assertEqual(sum(F(a) * v for a, v in zip(c, got.x)), got.value)
                counts["optimal"] += 1
        self.assertGreater(counts["optimal"], 150)
        self.assertGreater(counts["infeasible"], 50)

    def test_strong_duality(self):
        # primal: max c x, A x <= b, x >= 0 (b >= 0, so it is feasible);
        # dual:   min b y, A^T y >= c, y >= 0.
        rng = random.Random(3)
        seen = {"optimal": 0, "unbounded": 0}
        for _ in range(500):
            n, m = rng.randint(1, 4), rng.randint(1, 4)
            a = [[rng.randint(-3, 5) for _ in range(n)] for _ in range(m)]
            b = [rng.randint(0, 9) for _ in range(m)]
            c = [rng.randint(-4, 6) for _ in range(n)]
            primal = solve(c, [(a[i], "<=", b[i]) for i in range(m)])
            dual = solve(b, [([a[i][j] for i in range(m)], ">=", c[j]) for j in range(n)], maximize=False)
            if primal.status == "optimal":
                self.assertEqual(dual.status, "optimal", (a, b, c))
                self.assertEqual(primal.value, dual.value, (a, b, c))
                seen["optimal"] += 1
            else:
                self.assertEqual(primal.status, "unbounded")
                self.assertEqual(dual.status, "infeasible", (a, b, c))
                seen["unbounded"] += 1
        self.assertGreater(seen["optimal"], 100)
        self.assertGreater(seen["unbounded"], 20)

    def test_answers_are_feasible_and_no_feasible_probe_beats_them(self):
        rng = random.Random(4)
        for _ in range(150):
            c, cons, mx = random_lp(rng)
            r = solve(c, cons, mx)
            if r.status != "optimal":
                continue
            for _ in range(60):
                probe = [F(rng.randint(0, 40), rng.randint(1, 4)) for _ in c]
                if feasible(probe, cons):
                    val = sum(F(a) * v for a, v in zip(c, probe))
                    self.assertTrue(val <= r.value if mx else val >= r.value, (c, cons, probe))


class Validation(unittest.TestCase):
    def test_bad_input(self):
        with self.assertRaises(TypeError):
            solve([1.5], [])
        with self.assertRaises(TypeError):
            solve([1], [([True], "<=", 1)])
        with self.assertRaises(ValueError):
            solve([1], [([1], "<", 1)])
        with self.assertRaises(ValueError):
            solve([1, 2], [([1], "<=", 1)])


class ParserTest(unittest.TestCase):
    def test_parse(self):
        names, c, rows, mx = parse_lp("max: 3x + 2 y  # profit\nx + y <= 4\n1/2 x - y >= -1\n\n y = 1.5\n")
        self.assertEqual((names, c, mx), (["x", "y"], [3, 2], True))
        self.assertEqual(rows, [([1, 1], "<=", 4), ([F(1, 2), -1], ">=", -1), ([0, 1], "=", F(3, 2))])

    def test_names_and_minimise(self):
        names, c, rows, mx = parse_lp("Minimize: cost_a + 2.5*b2\n cost_a + b2 >= 3")
        self.assertEqual((names, c, mx), (["cost_a", "b2"], [1, F(5, 2)], False))

    def test_variables_only_in_constraints_get_zero_cost(self):
        names, c, _, _ = parse_lp("max: x\nx + z <= 3")
        self.assertEqual((names, c), (["x", "z"], [1, 0]))

    def test_repeated_terms_add(self):
        names, c, rows, _ = parse_lp("max: x + x\nx + x - 3x <= 1")
        self.assertEqual((c, rows[0][0]), ([2], [-1]))

    def test_errors(self):
        for text in ["", "x + y <= 3", "max: x\nx + y", "max: x\nx + 3 <= 4", "max: x\nx y <= 3", "max: \nx <= 1", "max: x\nx <= y"]:
            with self.assertRaises(ValueError, msg=text):
                parse_lp(text)


class CliTest(unittest.TestCase):
    def test_optimal(self):
        code, out, _ = run("-", stdin=b"max: 3x + 2y\nx + y <= 4\nx + 3y <= 6\n")
        self.assertEqual((code, out), (0, "status: optimal\nobjective: 12\nx = 4\ny = 0\n"))

    def test_fraction_output(self):
        code, out, _ = run("-", stdin=b"min: 2x + 3y\nx + 2y >= 4\n3x + y >= 6\n")
        self.assertEqual((code, out), (0, "status: optimal\nobjective: 34/5\nx = 8/5\ny = 6/5\n"))

    def test_infeasible_and_unbounded(self):
        self.assertEqual(run("-", stdin=b"max: x\nx >= 2\nx <= 1\n")[:2], (1, "status: infeasible\n"))
        self.assertEqual(run("-", stdin=b"max: x\nx - y <= 1\n")[:2], (1, "status: unbounded\n"))

    def test_errors(self):
        code, _, err = run("-", stdin=b"max: x\nx +\n")
        self.assertEqual(code, 2)
        self.assertIn("line 2", err)
        self.assertEqual(run(os.path.join(HERE, "no-such-file"))[0], 2)
        self.assertEqual(run("-", stdin=b"\xff")[0], 2)
        self.assertEqual(run()[0], 2)


if __name__ == "__main__":
    unittest.main()
