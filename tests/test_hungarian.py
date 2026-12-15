import itertools
import os
import random
import subprocess
import sys
import unittest
from fractions import Fraction as F

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "hungarian.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from hungarian import assign, parse_matrix  # noqa: E402


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8").replace("\r\n", "\n"), p.stderr.decode("utf-8")


def brute(cost, maximize=False):
    n, m = len(cost), len(cost[0])
    pick = max if maximize else min
    return pick(sum(cost[i][c] for i, c in enumerate(cols)) for cols in itertools.permutations(range(m), n))


class AssignTests(unittest.TestCase):
    def test_classic(self):
        total, cols = assign([[4, 1, 3], [2, 0, 5], [3, 2, 2]])
        self.assertEqual(total, 5)
        self.assertEqual(sorted(cols), [0, 1, 2])

    def test_against_brute_force(self):
        rng = random.Random(1)
        for _ in range(4000):
            n = rng.randint(1, 6)
            m = rng.randint(n, 7)
            top = rng.choice([1, 3, 50])
            cost = [[rng.randint(-top, top) for _ in range(m)] for _ in range(n)]
            for mx in (False, True):
                total, cols = assign(cost, mx)
                self.assertEqual(total, brute(cost, mx), (cost, mx))
                self.assertEqual(len(set(cols)), n)
                self.assertEqual(total, sum(cost[i][c] for i, c in enumerate(cols)))

    def test_exact_fractions(self):
        rng = random.Random(2)
        for _ in range(500):
            n = rng.randint(1, 5)
            cost = [[F(rng.randint(-20, 20), rng.randint(1, 7)) for _ in range(n)] for _ in range(n)]
            self.assertEqual(assign(cost)[0], brute(cost))

    def test_adding_a_constant_to_a_row_or_column(self):
        rng = random.Random(3)
        for _ in range(300):
            n = rng.randint(2, 6)
            cost = [[rng.randint(0, 30) for _ in range(n)] for _ in range(n)]
            base = assign(cost)[0]
            r = rng.randrange(n)
            shifted = [[v + (7 if i == r else 0) for v in row] for i, row in enumerate(cost)]
            self.assertEqual(assign(shifted)[0], base + 7)

    def test_large_matrix_is_fast_and_a_valid_matching(self):
        rng = random.Random(4)
        n = 120
        cost = [[rng.randint(0, 10 ** 6) for _ in range(n)] for _ in range(n)]
        total, cols = assign(cost)
        self.assertEqual(sorted(cols), list(range(n)))
        # no single swap of two rows may improve the answer
        for _ in range(2000):
            i, j = rng.randrange(n), rng.randrange(n)
            swapped = cost[i][cols[j]] + cost[j][cols[i]]
            self.assertGreaterEqual(swapped, cost[i][cols[i]] + cost[j][cols[j]])

    def test_edge_cases(self):
        self.assertEqual(assign([]), (0, []))
        self.assertEqual(assign([[5]]), (5, [0]))
        self.assertEqual(assign([[0, 0], [0, 0]])[0], 0)
        self.assertEqual(assign([[9, 2, 9]]), (2, [1]))
        self.assertEqual(assign([[10 ** 40, 1], [1, 10 ** 40]])[0], 2)

    def test_bad_input(self):
        self.assertRaises(ValueError, assign, [[1, 2], [3]])
        self.assertRaises(ValueError, assign, [[1], [2]])
        self.assertRaises(TypeError, assign, [[1.5]])
        self.assertRaises(TypeError, assign, [[True]])

    def test_parse(self):
        self.assertEqual(parse_matrix("# c\n1 2/3\n\n0.5 4 # x\n"), [[1, F(2, 3)], [F(1, 2), 4]])
        with self.assertRaisesRegex(ValueError, "line 2"):
            parse_matrix("1 2\n1 x")


class CliTests(unittest.TestCase):
    def test_output(self):
        code, out, _ = run("-", stdin=b"4 1 3\n2 0 5\n3 2 2\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "total: 5\nrow 1 -> column 2  (1)\nrow 2 -> column 1  (2)\nrow 3 -> column 3  (2)\n")

    def test_max(self):
        code, out, _ = run("--max", "-", stdin=b"4 1 3\n2 0 5\n3 2 2\n")
        self.assertEqual((code, out.splitlines()[0]), (0, "total: 11"))

    def test_errors(self):
        for args, data in ((("-",), b"1 x\n"), (("-",), b"1 2\n3\n"), (("-",), b"1\n2\n"),
                           (("-",), b"\xff\xfe"), (("missing-file",), b""), ((), b"")):
            code, out, err = run(*args, stdin=data)
            self.assertEqual((code, out), (2, ""), args)
            self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
