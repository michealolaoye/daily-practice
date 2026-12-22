import hashlib
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "merkle.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from merkle import (  # noqa: E402
    EMPTY_ROOT, MerkleTree, leaf_hash, node_hash, verify_consistency, verify_inclusion,
)


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8").replace("\r\n", "\n"), p.stderr.decode("utf-8")


def leaves(n, salt=b""):
    return [salt + str(i).encode() for i in range(n)]


def level_root(items):
    """An independent way to the same root: pair neighbours level by level, carrying an odd one up."""
    level = [leaf_hash(x) for x in items]
    if not level:
        return hashlib.sha256(b"").digest()
    while len(level) > 1:
        nxt = [node_hash(level[i], level[i + 1]) for i in range(0, len(level) - 1, 2)]
        if len(level) % 2:
            nxt.append(level[-1])
        level = nxt
    return level[0]


def flip(h, bit):
    b = bytearray(h)
    b[bit // 8] ^= 1 << (bit % 8)
    return bytes(b)


class RootTests(unittest.TestCase):
    def test_known_values(self):
        self.assertEqual(MerkleTree().root().hex(), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        # the leaf hash of the empty string, from the Certificate Transparency test suite
        self.assertEqual(MerkleTree([b""]).root().hex(), "6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d")
        self.assertEqual(EMPTY_ROOT, MerkleTree().root())

    def test_raw_definition_with_plain_hashlib(self):
        sha = lambda b: hashlib.sha256(b).digest()  # noqa: E731
        a, b, c = (sha(b"\x00" + x) for x in (b"a", b"b", b"c"))
        self.assertEqual(leaf_hash(b"a"), a)
        self.assertEqual(node_hash(a, b), sha(b"\x01" + a + b))
        self.assertEqual(MerkleTree([b"a", b"b"]).root(), sha(b"\x01" + a + b))
        # three leaves split as (a b) | c, not a | (b c)
        self.assertEqual(MerkleTree([b"a", b"b", b"c"]).root(), sha(b"\x01" + sha(b"\x01" + a + b) + c))

    def test_against_level_by_level_construction(self):
        for n in range(0, 130):
            self.assertEqual(MerkleTree(leaves(n)).root(), level_root(leaves(n)), n)

    def test_prefix_roots(self):
        t = MerkleTree(leaves(50))
        for size in range(51):
            self.assertEqual(t.root(size), level_root(leaves(size)), size)
        self.assertRaises(ValueError, t.root, 51)

    def test_order_matters_and_leaf_is_not_a_node(self):
        self.assertNotEqual(MerkleTree([b"a", b"b"]).root(), MerkleTree([b"b", b"a"]).root())
        # second-preimage defence: a leaf holding two hashes is not the node over them
        a, b = leaf_hash(b"a"), leaf_hash(b"b")
        self.assertNotEqual(MerkleTree([a + b]).root(), node_hash(a, b))

    def test_append(self):
        t = MerkleTree(leaves(5))
        before = t.root()
        t.append(b"5")
        self.assertEqual(t.root(), level_root(leaves(6)))
        self.assertEqual(t.root(5), before)


class InclusionTests(unittest.TestCase):
    def test_every_leaf_in_every_size(self):
        for n in range(1, 41):
            t = MerkleTree(leaves(n))
            for i in range(n):
                proof = t.inclusion_proof(i)
                self.assertLessEqual(len(proof), (n - 1).bit_length())
                self.assertTrue(verify_inclusion(leaf_hash(leaves(n)[i]), i, n, proof, t.root()), (n, i))

    def test_proofs_against_older_sizes(self):
        t = MerkleTree(leaves(30))
        for size in range(1, 31):
            for i in range(size):
                self.assertTrue(verify_inclusion(leaf_hash(leaves(30)[i]), i, size, t.inclusion_proof(i, size), t.root(size)))

    def test_every_single_change_is_rejected(self):
        for n in range(1, 18):
            t = MerkleTree(leaves(n))
            root = t.root()
            for i in range(n):
                proof = t.inclusion_proof(i)
                leaf = leaf_hash(leaves(n)[i])
                self.assertFalse(verify_inclusion(leaf_hash(b"other"), i, n, proof, root))
                self.assertFalse(verify_inclusion(leaf, i, n, proof, flip(root, 3)))
                for j in range(n + 2):
                    if (j, n) != (i, n):
                        self.assertFalse(verify_inclusion(leaf, j, n, proof, root), (n, i, j))
                # The root does not commit to the size, so a proof can also verify at another size
                # when it has the same shape (see test_size_is_not_bound_by_the_root). A different
                # shape, meaning a different proof length, is always rejected.
                big = MerkleTree(leaves(n + 3))
                for size in range(i + 1, n + 3):
                    if len(big.inclusion_proof(i, size)) != len(proof):
                        self.assertFalse(verify_inclusion(leaf, i, size, proof, root), (n, i, size))
                for size in range(0, i + 1):
                    self.assertFalse(verify_inclusion(leaf, i, size, proof, root), (n, i, size))
                for k in range(len(proof)):
                    self.assertFalse(verify_inclusion(leaf, i, n, proof[:k] + [flip(proof[k], 9)] + proof[k + 1:], root))
                self.assertFalse(verify_inclusion(leaf, i, n, proof + [root], root))
                if proof:
                    self.assertFalse(verify_inclusion(leaf, i, n, proof[:-1], root))

    def test_size_is_not_bound_by_the_root(self):
        # Leaf 0 of a 3-leaf tree: [h(1), h(2)]. As a 4-leaf proof the second hash would be a
        # subtree hash, but the verifier cannot tell, so it accepts. The size must come from a
        # trusted signed tree head.
        t = MerkleTree(leaves(3))
        proof = t.inclusion_proof(0)
        self.assertTrue(verify_inclusion(leaf_hash(b"0"), 0, 3, proof, t.root()))
        self.assertTrue(verify_inclusion(leaf_hash(b"0"), 0, 4, proof, t.root()))
        self.assertNotEqual(MerkleTree(leaves(4)).root(), t.root())

    def test_bad_arguments(self):
        t = MerkleTree(leaves(4))
        self.assertRaises(ValueError, t.inclusion_proof, 4)
        self.assertRaises(ValueError, t.inclusion_proof, -1)
        self.assertRaises(ValueError, t.inclusion_proof, 0, 5)
        self.assertFalse(verify_inclusion(leaf_hash(b"0"), 0, 0, [], EMPTY_ROOT))

    def test_large_tree(self):
        t = MerkleTree(leaves(20000))
        for i in (0, 1, 9999, 16383, 16384, 19999):
            self.assertTrue(verify_inclusion(leaf_hash(leaves(20000)[i]), i, 20000, t.inclusion_proof(i), t.root()))


class ConsistencyTests(unittest.TestCase):
    def test_every_pair_of_sizes(self):
        for n in range(0, 41):
            t = MerkleTree(leaves(n))
            for m in range(0, n + 1):
                proof = t.consistency_proof(m)
                self.assertTrue(verify_consistency(m, n, t.root(m), t.root(), proof), (m, n))

    def test_every_single_change_is_rejected(self):
        for n in range(2, 20):
            t = MerkleTree(leaves(n))
            for m in range(1, n):
                proof = t.consistency_proof(m)
                old, new = t.root(m), t.root()
                self.assertFalse(verify_consistency(m, n, flip(old, 5), new, proof), (m, n))
                self.assertFalse(verify_consistency(m, n, old, flip(new, 5), proof), (m, n))
                for k in range(len(proof)):
                    self.assertFalse(verify_consistency(m, n, old, new, proof[:k] + [flip(proof[k], 1)] + proof[k + 1:]), (m, n, k))
                self.assertFalse(verify_consistency(m, n, old, new, proof + [new]), (m, n))
                if proof:
                    self.assertFalse(verify_consistency(m, n, old, new, proof[:-1]), (m, n))
                for other in range(0, n + 3):
                    if other != m:
                        self.assertFalse(verify_consistency(other, n, old, new, proof) and other != 0, (m, other, n))

    def test_a_rewritten_history_has_no_proof(self):
        honest = MerkleTree(leaves(10))
        forged = MerkleTree(leaves(10, b"x")[:3] + leaves(10)[3:])
        proof = forged.consistency_proof(6)
        self.assertFalse(verify_consistency(6, 10, honest.root(6), forged.root(), proof))
        self.assertTrue(verify_consistency(6, 10, forged.root(6), forged.root(), proof))

    def test_equal_and_empty_sizes(self):
        t = MerkleTree(leaves(7))
        self.assertTrue(verify_consistency(7, 7, t.root(), t.root(), []))
        self.assertFalse(verify_consistency(7, 7, t.root(), t.root(), [t.root()]))
        self.assertFalse(verify_consistency(7, 7, t.root(), flip(t.root(), 0), []))
        self.assertTrue(verify_consistency(0, 7, EMPTY_ROOT, t.root(), []))
        self.assertFalse(verify_consistency(0, 7, t.root(), t.root(), []))
        self.assertFalse(verify_consistency(8, 7, t.root(), t.root(), []))

    def test_random_growth(self):
        rng = random.Random(1)
        t = MerkleTree()
        roots = [t.root()]
        for i in range(200):
            t.append(rng.randbytes(rng.randint(0, 20)))
            roots.append(t.root())
        for _ in range(500):
            m = rng.randint(0, 200)
            n = rng.randint(m, 200)
            self.assertTrue(verify_consistency(m, n, roots[m], roots[n], t.consistency_proof(m, n)), (m, n))

    def test_bad_arguments(self):
        t = MerkleTree(leaves(5))
        self.assertRaises(ValueError, t.consistency_proof, 6)
        self.assertRaises(ValueError, t.consistency_proof, 4, 3)
        self.assertRaises(ValueError, t.consistency_proof, -1)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "log.txt")
        with open(self.path, "wb") as f:
            f.write(b"alpha\r\nbeta\r\ngamma\r\ndelta\r\nepsilon\r\n")

    def tearDown(self):
        self.dir.cleanup()

    def test_root_matches_the_library(self):
        code, out, _ = run("root", self.path)
        want = MerkleTree([b"alpha", b"beta", b"gamma", b"delta", b"epsilon"]).root().hex()
        self.assertEqual((code, out), (0, f"size 5\nroot {want}\n"))

    def test_prove_then_verify(self):
        code, out, _ = run("prove", self.path, "2")
        self.assertEqual(code, 0)
        lines = out.split()
        root, proof = lines[3], lines[4:]
        self.assertEqual(run("verify", root, "5", "2", "gamma", *proof)[:2], (0, "valid\n"))
        self.assertEqual(run("verify", root, "5", "2", "gammA", *proof)[:2], (1, "invalid\n"))
        self.assertEqual(run("verify", root, "5", "3", "gamma", *proof)[:2], (1, "invalid\n"))

    def test_consistency_output_verifies(self):
        code, out, _ = run("consistency", self.path, "3")
        self.assertEqual(code, 0)
        lines = out.split("\n")
        old, new, proof = bytes.fromhex(lines[0].split()[2]), bytes.fromhex(lines[1].split()[2]), [bytes.fromhex(x) for x in lines[2:] if x]
        self.assertTrue(verify_consistency(3, 5, old, new, proof))

    def test_stdin_and_empty_input(self):
        code, out, _ = run("root", "-", stdin=b"")
        self.assertEqual((code, out), (0, f"size 0\nroot {EMPTY_ROOT.hex()}\n"))

    def test_errors(self):
        for args in (("prove", self.path, "9"), ("prove", self.path, "x"), ("root", "missing-file"),
                     ("verify", "zz", "5", "2", "a"), ("consistency", self.path, "9"), ("nope",), ()):
            code, out, err = run(*args)
            self.assertEqual((code, out), (2, ""), args)
            self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
