import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "lca.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from lca import Tree, parse  # noqa: E402


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8").replace("\r\n", "\n"), p.stderr.decode("utf-8")


def random_tree(rng, n, shape):
    """Edges of a random tree on 0..n-1; 'path' and 'star' are the extreme shapes."""
    edges = []
    for v in range(1, n):
        if shape == "path":
            u = v - 1
        elif shape == "star":
            u = 0
        else:
            u = rng.randrange(v)
        edges.append((u, v) if rng.random() < 0.5 else (v, u))
    labels = list(range(n))
    rng.shuffle(labels)
    return [(labels[a], labels[b]) for a, b in edges], labels[0]


def chain_to_root(tree, v):
    chain = [v]
    while tree.parent[chain[-1]] is not None:
        chain.append(tree.parent[chain[-1]])
    return chain


def slow_lca(tree, a, b):
    seen = set(chain_to_root(tree, a))
    return next(x for x in chain_to_root(tree, b) if x in seen)


def bfs_distance(edges, a, b):
    adj = {}
    for x, y in edges:
        adj.setdefault(x, []).append(y)
        adj.setdefault(y, []).append(x)
    dist, todo = {a: 0}, [a]
    for x in todo:
        for y in adj.get(x, []):
            if y not in dist:
                dist[y] = dist[x] + 1
                todo.append(y)
    return dist[b]


class LcaTests(unittest.TestCase):
    def test_every_pair_on_random_trees(self):
        rng = random.Random(1)
        for shape in ("random", "path", "star"):
            for _ in range(150):
                n = rng.randint(1, 30)
                edges, root = random_tree(rng, n, shape)
                tree = Tree(edges, root)
                nodes = list(tree.parent)
                for a in nodes:
                    for b in nodes:
                        want = slow_lca(tree, a, b)
                        self.assertEqual(tree.lca(a, b), want, (shape, edges, root, a, b))
                        self.assertEqual(tree.lca_euler(a, b), want, (shape, edges, root, a, b))

    def test_distance_matches_breadth_first_search(self):
        rng = random.Random(2)
        for _ in range(100):
            edges, root = random_tree(rng, rng.randint(2, 25), "random")
            tree = Tree(edges, root)
            for a in tree.parent:
                for b in tree.parent:
                    self.assertEqual(tree.distance(a, b), bfs_distance(edges, a, b))

    def test_kth_ancestor(self):
        rng = random.Random(3)
        for _ in range(100):
            edges, root = random_tree(rng, rng.randint(1, 30), "random")
            tree = Tree(edges, root)
            for v in tree.parent:
                chain = chain_to_root(tree, v)
                for k in range(len(chain) + 3):
                    self.assertEqual(tree.ancestor(v, k), chain[k] if k < len(chain) else None, (edges, v, k))

    def test_huge_k_is_none_not_a_wrapped_answer(self):
        tree = Tree([(0, 1), (1, 2)], 0)
        self.assertIsNone(tree.ancestor(2, 2 ** 40))
        self.assertEqual(tree.ancestor(2, 2), 0)

    def test_large_paths_and_stars_work_without_recursion(self):
        n = 100000
        path = Tree([(i, i + 1) for i in range(n)], 0)
        self.assertEqual(path.lca(n, n // 2), n // 2)
        self.assertEqual(path.lca_euler(n, n // 2), n // 2)
        self.assertEqual(path.ancestor(n, n), 0)
        star = Tree([(0, i) for i in range(1, n)], 0)
        self.assertEqual(star.lca(5, 99999), 0)

    def test_single_node(self):
        tree = Tree([], "only")
        self.assertEqual((tree.lca("only", "only"), tree.lca_euler("only", "only")), ("only", "only"))

    def test_bad_trees_and_queries(self):
        with self.assertRaisesRegex(ValueError, "cycle"):
            Tree([(0, 1), (1, 2), (2, 0)], 0)
        with self.assertRaisesRegex(ValueError, "cycle"):
            Tree([(0, 1), (0, 1)], 0)
        with self.assertRaisesRegex(ValueError, "cycle"):
            Tree([(0, 1), (1, 2), (1, 2)], 0)  # a repeated edge below the root
        with self.assertRaisesRegex(ValueError, "not connected"):
            Tree([(0, 1), (2, 3)], 0)
        tree = Tree([(0, 1)], 0)
        self.assertRaises(KeyError, tree.lca, 0, 9)
        self.assertRaises(KeyError, tree.lca_euler, 9, 0)
        self.assertRaises(ValueError, tree.ancestor, 1, -1)

    def test_parse(self):
        self.assertEqual(parse("# t\na b\n\nb c # x\n"), [("a", "b"), ("b", "c")])
        with self.assertRaisesRegex(ValueError, "line 2"):
            parse("a b\na\n")


class CliTests(unittest.TestCase):
    def test_queries(self):
        code, out, _ = run("-", "r", "c", "d", "c", "r", stdin=b"r a\na c\na d\nr e\n")
        self.assertEqual((code, out), (0, "c d: lca a, distance 2\nc r: lca r, distance 2\n"))

    def test_non_ascii_names(self):
        code, out, _ = run("-", "Èkó", "Ìbàdàn", "Èkó", stdin="Èkó Ìbàdàn\n".encode("utf-8"))
        self.assertEqual((code, out), (0, "Ìbàdàn Èkó: lca Èkó, distance 1\n"))

    def test_errors(self):
        for args, data in ((("-", "r", "a", "zzz"), b"r a\n"), (("-", "r", "a", "r"), b"r a\nr a b\n"),
                           (("-", "r", "a", "r"), b"r a\nb c\n"), (("-", "r", "a", "r"), b"\xff\xfe"),
                           (("missing-file", "r", "a", "r"), b""), (("-", "r", "a"), b""), ((), b"")):
            code, out, err = run(*args, stdin=data)
            self.assertEqual((code, out), (2, ""), args)
            self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
