import hashlib
import hmac
import io
import os
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import sha256 as mine  # noqa: E402
from sha256 import SHA256, hmac_sha256, sha256  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "sha256.py")

# FIPS 180-4 / NIST example values.
NIST = [
    (b"", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
    (b"abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
    (
        b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
        "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1",
    ),
    (
        b"abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmnoijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu",
        "cf5b16a778af8380036ce59e7b0492370b249b11e8f07a51afac45037afee9d1",
    ),
]

# RFC 4231 HMAC-SHA-256 test cases 1, 2, 3, 6 and 7.
RFC4231 = [
    (b"\x0b" * 20, b"Hi There", "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"),
    (b"Jefe", b"what do ya want for nothing?", "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"),
    (b"\xaa" * 20, b"\xdd" * 50, "773ea91e36800e46854db8ebd09181a72959098b3ef8c122d9635514ced565fe"),
    (
        b"\xaa" * 131,
        b"Test Using Larger Than Block-Size Key - Hash Key First",
        "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54",
    ),
    (
        b"\xaa" * 131,
        b"This is a test using a larger than block-size key and a larger than block-size data. "
        b"The key needs to be hashed before being used by the HMAC algorithm.",
        "9b09ffa71b942fcb27635fbcd5b0e944bfdc63644f0713938a7f51535c3a35e2",
    ),
]


class VectorTests(unittest.TestCase):
    def test_nist_examples(self):
        for data, want in NIST:
            self.assertEqual(sha256(data).hexdigest(), want, data[:20])

    def test_one_million_a(self):
        h = SHA256()
        chunk = b"a" * 1000
        for _ in range(1000):
            h.update(chunk)
        self.assertEqual(h.hexdigest(), "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0")

    def test_rfc4231_hmac(self):
        for key, msg, want in RFC4231:
            self.assertEqual(hmac_sha256(key, msg).hex(), want)


class AgainstHashlibTests(unittest.TestCase):
    def test_every_length_around_the_padding_boundaries(self):
        # 55 bytes is the longest message that pads into one block; 56..63 force a
        # second block; 64 and 65 cross a block boundary exactly.
        rng = random.Random(1)
        for n in list(range(0, 200)) + [255, 256, 257, 511, 512, 513, 1000, 4097]:
            data = bytes(rng.randrange(256) for _ in range(n))
            self.assertEqual(sha256(data).digest(), hashlib.sha256(data).digest(), n)

    def test_split_updates_give_the_same_answer(self):
        rng = random.Random(2)
        for _ in range(200):
            data = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 400)))
            h = SHA256()
            i = 0
            while i < len(data):
                step = rng.choice([0, 1, 2, 7, 31, 63, 64, 65, 128])
                h.update(data[i : i + step])
                i += step
            h.update(data[i:])
            self.assertEqual(h.hexdigest(), hashlib.sha256(data).hexdigest())

    def test_random_hmac(self):
        rng = random.Random(3)
        for _ in range(200):
            key = bytes(rng.randrange(256) for _ in range(rng.choice([0, 1, 32, 63, 64, 65, 200])))
            msg = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 300)))
            self.assertEqual(hmac_sha256(key, msg), hmac.new(key, msg, hashlib.sha256).digest())


class InterfaceTests(unittest.TestCase):
    def test_digest_can_be_called_midway_and_hashing_continues(self):
        h = SHA256(b"hello ")
        first = h.hexdigest()
        self.assertEqual(first, hashlib.sha256(b"hello ").hexdigest())
        self.assertEqual(h.hexdigest(), first)  # calling twice changes nothing
        h.update(b"world")
        self.assertEqual(h.hexdigest(), hashlib.sha256(b"hello world").hexdigest())

    def test_copy_is_independent(self):
        a = SHA256(b"prefix-")
        b = a.copy()
        a.update(b"one")
        b.update(b"two")
        self.assertEqual(a.hexdigest(), hashlib.sha256(b"prefix-one").hexdigest())
        self.assertEqual(b.hexdigest(), hashlib.sha256(b"prefix-two").hexdigest())

    def test_accepts_bytes_like_objects(self):
        want = hashlib.sha256(b"abc").digest()
        self.assertEqual(sha256(bytearray(b"abc")).digest(), want)
        self.assertEqual(sha256(memoryview(b"abc")).digest(), want)

    def test_strings_are_refused(self):
        with self.assertRaises(TypeError):
            sha256("abc")
        with self.assertRaises(TypeError):
            SHA256().update("abc")

    def test_attributes_match_hashlib(self):
        h = hashlib.sha256()
        s = SHA256()
        self.assertEqual((s.digest_size, s.block_size, s.name), (h.digest_size, h.block_size, h.name))

    def test_hash_stream_reads_in_chunks(self):
        data = os.urandom(5000)
        self.assertEqual(mine.hash_stream(io.BytesIO(data), chunk=97), hashlib.sha256(data).hexdigest())


class CliTests(unittest.TestCase):
    def run_cli(self, *args, input=b""):
        r = subprocess.run([sys.executable, "-I", SCRIPT, *args], input=input, capture_output=True)
        return r.returncode, r.stdout.decode().replace("\r\n", "\n"), r.stderr.decode()

    def test_stdin(self):
        code, out, _ = self.run_cli(input=b"abc")
        self.assertEqual((code, out), (0, NIST[1][1] + "  -\n"))

    def test_files_and_binary_content(self):
        with tempfile.TemporaryDirectory() as d:
            a = os.path.join(d, "a.bin")
            b = os.path.join(d, "b.txt")
            with open(a, "wb") as f:
                f.write(bytes(range(256)) * 10)
            with open(b, "wb") as f:
                f.write(b"line one\r\nline two\r\n")  # CRLF must not be altered
            code, out, _ = self.run_cli(a, b)
            self.assertEqual(code, 0)
            want = [
                f"{hashlib.sha256(bytes(range(256)) * 10).hexdigest()}  {a}",
                f"{hashlib.sha256(b'line one' + bytes([13, 10]) + b'line two' + bytes([13, 10])).hexdigest()}  {b}",
            ]
            self.assertEqual(out.splitlines(), want)

    def test_missing_file_exits_1_but_keeps_going(self):
        with tempfile.TemporaryDirectory() as d:
            good = os.path.join(d, "g")
            with open(good, "wb") as f:
                f.write(b"abc")
            code, out, err = self.run_cli(os.path.join(d, "nope"), good)
            self.assertEqual(code, 1)
            self.assertIn("nope", err)
            self.assertTrue(out.startswith(NIST[1][1]))

    def test_directory_argument_is_an_error_not_a_crash(self):
        with tempfile.TemporaryDirectory() as d:
            code, out, err = self.run_cli(d)
            self.assertEqual((code, out), (1, ""))
            self.assertTrue(err.startswith("sha256: "))

    def test_unknown_option_exits_2(self):
        self.assertEqual(self.run_cli("--nope")[0], 2)


if __name__ == "__main__":
    unittest.main()
