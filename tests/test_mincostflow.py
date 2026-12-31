import itertools
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "mincostflow.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from mincostflow import min_cost_flow, parse, potentials  # noqa: E402


def balance(n, arcs, per_arc):
    net = [0] * n
    for (u, v, _, _), f in zip(arcs, per_arc):
        net[u] -= f
        net[v] += f
    return net


def brute(n, arcs, source, sink, limit=None):
    """Try every integer flow: the largest amount, then the lowest cost."""
    best = (0, 0)
    for per_arc in itertools.product(*(range(a[2] + 1) for a in arcs)):
        net = balance(n, arcs, per_arc)
        amount = net[sink]
        if amount < 0 or net[source] != -amount:
            continue
        if any(net[v] for v in range(n) if v not in (source, sink)):
            continue
        if limit is not None and amount > limit:
            continue
        price = sum(f * a[3] for a, f in zip(arcs, per_arc))
        if amount > best[0] or (amount == best[0] and price < best[1]):
            best = (amount, price)
    return best


def has_negative_cycle(n, arcs):
    distance = [0] * n
    for _ in range(n + 1):
        changed = False
        for u, v, capacity, price in arcs:
            if capacity and distance[u] + price < distance[v]:
                distance[v] = distance[u] + price
                changed = True
    return changed


def run(*args, stdin=""):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


class Flow(unittest.TestCase):
    def check(self, n, arcs, source, sink, limit=None):
        flow, total, per_arc = min_cost_flow(n, arcs, source, sink, limit)
        for (_, _, capacity, _), f in zip(arcs, per_arc):
            self.assertTrue(0 <= f <= capacity)
        expected = [0] * n
        expected[source], expected[sink] = -flow, flow
        self.assertEqual(balance(n, arcs, per_arc), expected)
        self.assertEqual(sum(f * a[3] for a, f in zip(arcs, per_arc)), total)
        price = potentials(n, arcs, per_arc)
        for (u, v, capacity, c), f in zip(arcs, per_arc):
            if f < capacity:
                self.assertGreaterEqual(c + price[u] - price[v], 0)
            if f > 0:
                self.assertLessEqual(c + price[u] - price[v], 0)
        return flow, total

    def test_must_undo_an_earlier_path(self):
        # the cheapest first path uses 1 -> 2, which the second unit has to give back
        arcs = [(0, 1, 1, 1), (0, 2, 1, 5), (1, 2, 1, -2), (1, 3, 1, 5), (2, 3, 1, 1)]
        self.assertEqual(self.check(4, arcs, 0, 3), (2, 12))
        self.assertEqual(self.check(4, arcs, 0, 3, limit=1), (1, 0))

    def test_no_route_and_zero_limit(self):
        self.assertEqual(self.check(3, [(0, 1, 5, 1)], 0, 2), (0, 0))
        self.assertEqual(self.check(2, [(0, 1, 5, 1)], 0, 1, limit=0), (0, 0))
        self.assertEqual(self.check(2, [(0, 1, 5, 1)], 0, 1, limit=3), (3, 3))
        self.assertEqual(self.check(2, [(0, 1, 5, 1)], 0, 1, limit=9), (5, 5))

    def test_parallel_and_opposite_arcs(self):
        arcs = [(0, 1, 2, 3), (0, 1, 2, 1), (1, 0, 4, 0)]
        self.assertEqual(self.check(2, arcs, 0, 1), (4, 8))
        self.assertEqual(self.check(2, arcs, 0, 1, limit=2), (2, 2))

    def test_random_networks_against_brute_force(self):
        rng = random.Random(20261231)
        done = negative = 0
        while done < 1500:
            n = rng.randint(2, 5)
            arcs = [(rng.randrange(n), rng.randrange(n), rng.randint(0, 2), rng.randint(-3, 6))
                    for _ in range(rng.randint(1, 7))]
            source, sink = rng.sample(range(n), 2)
            if has_negative_cycle(n, arcs):
                negative += 1
                with self.assertRaises(ValueError):
                    min_cost_flow(n, arcs, source, sink)
                continue
            limit = rng.choice([None, None, 0, 1, 2, 3])
            self.assertEqual(self.check(n, arcs, source, sink, limit),
                             brute(n, arcs, source, sink, limit), (n, arcs, source, sink, limit))
            done += 1
        self.assertGreater(negative, 50)

    def test_larger_networks_are_certified(self):
        rng = random.Random(3)
        for _ in range(30):
            n = 40
            arcs = [(rng.randrange(n), rng.randrange(n), rng.randint(0, 20), rng.randint(0, 50))
                    for _ in range(200)]
            self.check(n, arcs, 0, 1)

    def test_negative_cycle_away_from_the_source(self):
        with self.assertRaises(ValueError):
            min_cost_flow(4, [(0, 1, 1, 1), (2, 3, 1, -1), (3, 2, 1, 0)], 0, 1)

    def test_certificate_rejects_a_costlier_flow(self):
        with self.assertRaises(ValueError):
            potentials(2, [(0, 1, 1, 5), (0, 1, 1, 1)], [1, 0])

    def test_bad_arguments(self):
        with self.assertRaisesRegex(ValueError, "must differ"):
            min_cost_flow(2, [], 0, 0)
        for args in [(2, [], 0, 2), (2, [], -1, 1), (2, [(0, 2, 1, 1)], 0, 1),
                     (2, [(0, 1, -1, 1)], 0, 1), (2, [], 0, 1, -1)]:
            with self.assertRaises(ValueError, msg=args):
                min_cost_flow(*args)


class CommandLine(unittest.TestCase):
    NETWORK = "# two routes\ns a 2 1\na t 2 1\ns t 1 5\n"

    def test_parse(self):
        self.assertEqual(parse(["\n", "# x\n", "a b 3 -4\n"]), (["a", "b"], [(0, 1, 3, -4)]))

    def test_output(self):
        code, out, _ = run("s", "t", stdin=self.NETWORK)
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), ["flow 3 cost 9", "s a 2", "a t 2", "s t 1"])
        self.assertEqual(run("s", "t", "--limit", "1", stdin=self.NETWORK)[1],
                         "flow 1 cost 2\ns a 1\na t 1\n")

    def test_file_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "net.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.NETWORK)
            self.assertEqual(run("s", "t", path, "--limit", "0")[:2], (0, "flow 0 cost 0\n"))

    def test_errors(self):
        for stdin, message in [("a b 1\n", "line 1"), ("a b x 1\n", "line 1"), ("a b 1 1\n", "no such node")]:
            code, _, err = run("s", "t", stdin=stdin)
            self.assertEqual(code, 1)
            self.assertIn(message, err)
        self.assertEqual(run("s", "t", "no-such-file")[0], 1)
        self.assertEqual(run("s")[0], 2)


if __name__ == "__main__":
    unittest.main()
