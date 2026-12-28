import hashlib
import os
import random
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "blake2.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from blake2 import Blake2, blake2b, blake2s  # noqa: E402

REF = {"b": hashlib.blake2b, "s": hashlib.blake2s}
MAX = {"b": (64, 64, 16, 16), "s": (32, 32, 8, 8)}  # digest, key, salt, person


def run(*args, stdin=b""):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=stdin, capture_output=True)
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), p.stderr.decode()


class Vectors(unittest.TestCase):
    def test_rfc7693_abc(self):
        self.assertEqual(
            blake2b(b"abc").hexdigest(),
            "ba80a53f981c4d0d6a2797b69f12f6e94c212f14685ac4b74b12bb6fdbffa2d1"
            "7d87c5392aab792dc252d5de4533cc9518d38aa8dbf1925ab92386edd4009923")
        self.assertEqual(
            blake2s(b"abc").hexdigest(),
            "508c5e8c327c14e2e1a72ba34eeb452f37458b209ed63a294d999b4c86675982")

    def test_empty_input(self):
        self.assertEqual(
            blake2b(b"").hexdigest(),
            "786a02f742015903c6c6fd852552d272912f4740e15847618a86e217f71f5419"
            "d25e1031afee585313896444934eb04b903a685b1448b755d56f701afe9be2ce")
        self.assertEqual(
            blake2s(b"").hexdigest(),
            "69217a3079908094e11121d042354a7c1f55b6482ca1a51e1b250dfd1ed0eef9")


class Differential(unittest.TestCase):
    def test_every_length_around_block_boundaries(self):
        rng = random.Random(1)
        for alg in "bs":
            block = 128 if alg == "b" else 64
            for n in sorted(set(list(range(0, 3 * block + 3)) + [5 * block, 5 * block + 1, 1000, 4096])):
                data = rng.randbytes(n)
                self.assertEqual(Blake2(data, alg=alg).digest(), REF[alg](data).digest(), (alg, n))

    def test_every_digest_size(self):
        data = b"digest sizes change the parameter block, not just the length"
        for alg in "bs":
            for size in range(1, MAX[alg][0] + 1):
                self.assertEqual(Blake2(data, alg=alg, digest_size=size).digest(),
                                 REF[alg](data, digest_size=size).digest(), (alg, size))

    def test_keys_of_every_length(self):
        rng = random.Random(2)
        for alg in "bs":
            for klen in range(0, MAX[alg][1] + 1):
                key = rng.randbytes(klen)
                for n in (0, 1, 63, 64, 65, 128, 129, 300):
                    data = rng.randbytes(n)
                    self.assertEqual(Blake2(data, alg=alg, key=key).digest(),
                                     REF[alg](data, key=key).digest(), (alg, klen, n))

    def test_salt_and_person_of_every_length(self):
        rng = random.Random(3)
        for alg in "bs":
            _, _, smax, pmax = MAX[alg]
            for ln in range(0, smax + 1):
                salt, person = rng.randbytes(ln), rng.randbytes(smax - ln)
                data = rng.randbytes(77)
                self.assertEqual(Blake2(data, alg=alg, salt=salt, person=person).digest(),
                                 REF[alg](data, salt=salt, person=person).digest(), (alg, ln))

    def test_everything_at_once_random(self):
        rng = random.Random(4)
        for _ in range(300):
            alg = rng.choice("bs")
            dmax, kmax, smax, pmax = MAX[alg]
            kw = dict(digest_size=rng.randint(1, dmax), key=rng.randbytes(rng.randint(0, kmax)),
                      salt=rng.randbytes(rng.randint(0, smax)), person=rng.randbytes(rng.randint(0, pmax)))
            data = rng.randbytes(rng.randint(0, 600))
            self.assertEqual(Blake2(data, alg=alg, **kw).digest(), REF[alg](data, **kw).digest())

    def test_chunked_updates_equal_one_shot(self):
        rng = random.Random(5)
        for alg in "bs":
            data = rng.randbytes(1500)
            for _ in range(40):
                h = Blake2(alg=alg, key=b"k")
                i = 0
                while i < len(data):
                    step = rng.choice([0, 1, 2, 63, 64, 65, 127, 128, 129, 500])
                    h.update(data[i:i + step])
                    i += step
                    if step == 0:
                        i += 1
                        h.update(data[i - 1:i])
                self.assertEqual(h.digest(), REF[alg](data, key=b"k").digest())

    def test_copy_and_repeat_digest(self):
        h = blake2b(b"abc" * 100)
        c = h.copy()
        c.update(b"more")
        self.assertEqual(h.digest(), hashlib.blake2b(b"abc" * 100).digest())
        self.assertEqual(h.digest(), h.digest())
        self.assertEqual(c.digest(), hashlib.blake2b(b"abc" * 100 + b"more").digest())
        with self.assertRaises(ValueError):
            h.update(b"x")


class Validation(unittest.TestCase):
    def test_limits_match_hashlib(self):
        for alg in "bs":
            dmax, kmax, smax, pmax = MAX[alg]
            bad = [dict(digest_size=0), dict(digest_size=dmax + 1), dict(key=b"k" * (kmax + 1)),
                   dict(salt=b"s" * (smax + 1)), dict(person=b"p" * (pmax + 1))]
            for kw in bad:
                with self.assertRaises(ValueError):
                    Blake2(alg=alg, **kw)
                with self.assertRaises(ValueError):
                    REF[alg](**kw)
        with self.assertRaises(ValueError):
            Blake2(alg="x")


class Cli(unittest.TestCase):
    def test_stdin_and_files(self):
        data = os.urandom(5000)
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "f.bin")
            with open(f, "wb") as fh:
                fh.write(data)
            code, out, _ = run("--alg", "s", "--len", "20", "--key", "6b6579", f)
            want = hashlib.blake2s(data, digest_size=20, key=b"key").hexdigest()
            self.assertEqual((code, out), (0, f"{want}  {f}\n"))
            code, out, _ = run("--salt", "0102", "--person", "ff", stdin=data)
            self.assertEqual(out, hashlib.blake2b(data, salt=b"\x01\x02", person=b"\xff").hexdigest() + "  -\n")
            code, out, err = run(f, os.path.join(d, "missing"))
            self.assertEqual(code, 1)
            self.assertEqual(out.split()[0], hashlib.blake2b(data).hexdigest())
            self.assertIn("missing", err)

    def test_bad_arguments_exit_2(self):
        for args in (["--len", "0"], ["--len", "65"], ["--key", "zz"], ["--alg", "s", "--len", "33"]):
            code, out, _ = run(*args, stdin=b"x")
            self.assertEqual((code, out), (2, ""), args)


if __name__ == "__main__":
    unittest.main()
