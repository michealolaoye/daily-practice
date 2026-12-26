import hashlib
import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "scrypt.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from scrypt import block_mix, salsa20_8, scrypt  # noqa: E402


def run(*args, stdin=b""):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode(), p.stderr.decode()


def reference(password, salt, n, r, p, dklen):
    return hashlib.scrypt(password, salt=salt, n=n, r=r, p=p, dklen=dklen, maxmem=2**30)


class VectorTest(unittest.TestCase):
    def test_rfc_7914_vectors(self):
        self.assertEqual(
            scrypt(b"", b"", 16, 1, 1, 64).hex(),
            "77d6576238657b203b19ca42c18a0497f16b4844e3074ae8dfdffa3fede21442"
            "fcd0069ded0948f8326a753a0fc81f17e8d3e0fb2e0d3628cf35e20c38d18906",
        )
        self.assertEqual(
            scrypt(b"password", b"NaCl", 1024, 8, 16, 64).hex(),
            "fdbabe1c9d3472007856e7190d01e9fe7c6ad7cbc8237830e77376634b373162"
            "2eaf30d92e22a3886ff109279d9830dac727afb94a83ee6d8360cbdfa2cc0640",
        )

    def test_salsa20_8_rfc_7914_example(self):
        data = bytes.fromhex(
            "7e879a214f3ec9867ca940e641718f26baee555b8c61c1b50df846116dcd3b1d"
            "ee24f319df9b3d8514121e4b5ac5aa3276021d2909c74829edebc68db8b8c25e"
        )
        out = salsa20_8(list(__import__("struct").unpack("<16I", data)))
        self.assertEqual(
            __import__("struct").pack("<16I", *out).hex(),
            "a41f859c6608cc993b81cacb020cef05044b2181a2fd337dfd7b1c6396682f29"
            "b4393168e3c9e6bcfe6bc5b7a06d96bae424cc102c91745c24ad673dc7618f81",
        )


class DifferentialTest(unittest.TestCase):
    def test_random_parameters_against_hashlib(self):
        rng = random.Random(1)
        for _ in range(30):
            n = 2 ** rng.randrange(1, 9)
            r, p = rng.randrange(1, 5), rng.randrange(1, 4)
            password = bytes(rng.randrange(256) for _ in range(rng.choice([0, 1, 7, 64, 65, 130])))
            salt = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 40)))
            dklen = rng.choice([1, 16, 32, 33, 64, 100])
            self.assertEqual(scrypt(password, salt, n, r, p, dklen), reference(password, salt, n, r, p, dklen),
                             (n, r, p, dklen, password, salt))

    def test_every_small_n_r_p_combination(self):
        for n in (2, 4, 8, 16):
            for r in (1, 2, 3):
                for p in (1, 2):
                    self.assertEqual(scrypt(b"pw", b"salt", n, r, p, 40), reference(b"pw", b"salt", n, r, p, 40), (n, r, p))

    def test_a_larger_run(self):
        self.assertEqual(scrypt(b"correct horse", b"battery", 512, 8, 1, 32), reference(b"correct horse", b"battery", 512, 8, 1, 32))

    def test_block_mix_keeps_shape_and_reorders(self):
        blocks = [[i * 16 + j for j in range(16)] for i in range(4)]
        mixed = block_mix(blocks)
        self.assertEqual((len(mixed), {len(b) for b in mixed}), (4, {16}))
        # The first and second halves of the output are the even and odd outputs of the chain.
        chain, x = [], blocks[-1]
        for b in blocks:
            x = salsa20_8([a ^ c for a, c in zip(x, b)])
            chain.append(x)
        self.assertEqual(mixed, [chain[0], chain[2], chain[1], chain[3]])


class ValidationTest(unittest.TestCase):
    def test_same_parameters_refused_as_hashlib_refuses_them(self):
        bad = [(0, 1, 1), (1, 1, 1), (3, 1, 1), (6, 1, 1), (-2, 1, 1), (16, 0, 1), (16, 1, 0), (16, -1, 1)]
        for n, r, p in bad:
            with self.assertRaises(ValueError, msg=str((n, r, p))):
                scrypt(b"p", b"s", n, r, p, 16)
            with self.assertRaises((ValueError, TypeError)):
                hashlib.scrypt(b"p", salt=b"s", n=n, r=r, p=p, dklen=16)
        for dklen in (0, -1):
            with self.assertRaises(ValueError):
                scrypt(b"p", b"s", 16, 1, 1, dklen)

    def test_memory_limit(self):
        with self.assertRaises(ValueError):
            scrypt(b"p", b"s", 2**14, 8, 1, 32, maxmem=1024 * 1024)
        scrypt(b"p", b"s", 4, 1, 1, 8, maxmem=128 * 5)
        with self.assertRaises(ValueError):
            scrypt(b"p", b"s", 4, 1, 1, 8, maxmem=128 * 5 - 1)


class CliTest(unittest.TestCase):
    def test_commands(self):
        code, out, _ = run("73616c74", "--n", "16", "--r", "2", "--p", "1", "--len", "20", stdin=b"secret\n")
        self.assertEqual((code, out.strip()), (0, reference(b"secret\n", b"salt", 16, 2, 1, 20).hex()))
        code, out, _ = run("", "--n", "16", "--r", "1", stdin=b"")
        self.assertEqual((code, out.strip()), (0, reference(b"", b"", 16, 1, 1, 32).hex()))
        for args in (("zz",), ("00", "--n", "10"), ("00", "--len", "0")):
            code, out, err = run(*args)
            self.assertEqual((code, out), (2, ""), args)
            self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
