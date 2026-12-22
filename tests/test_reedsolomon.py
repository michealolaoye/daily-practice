import itertools
import os
import random
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "reedsolomon.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

from reedsolomon import (  # noqa: E402
    EXP, LOG, Uncorrectable, decode, div, encode, generator, mul, poly_eval, syndromes,
)


def run(*args):
    p = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True)
    return p.returncode, p.stdout.decode().replace("\r\n", "\n"), p.stderr.decode()


def slow_mul(a, b):
    """Shift-and-add multiplication, with no tables."""
    out = 0
    while b:
        if b & 1:
            out ^= a
        a <<= 1
        if a & 0x100:
            a ^= 0x11D
        b >>= 1
    return out


def damage(word, positions, rng):
    out = bytearray(word)
    for p in positions:
        out[p] ^= rng.randrange(1, 256)
    return bytes(out)


class FieldTest(unittest.TestCase):
    def test_multiplication_matches_shift_and_add(self):
        for a in range(256):
            for b in range(256):
                self.assertEqual(mul(a, b), slow_mul(a, b))

    def test_division_undoes_multiplication(self):
        for a in range(256):
            for b in range(1, 256):
                self.assertEqual(div(mul(a, b), b), a)
        with self.assertRaises(ZeroDivisionError):
            div(1, 0)

    def test_two_generates_every_non_zero_element(self):
        self.assertEqual(sorted(EXP[:255]), list(range(1, 256)))
        self.assertTrue(all(EXP[LOG[v]] == v for v in range(1, 256)))


class EncodeTest(unittest.TestCase):
    def test_qr_code_hello_world(self):
        data = bytes([32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17])
        parity = bytes([196, 35, 39, 119, 235, 215, 231, 226, 93, 23])
        self.assertEqual(encode(data, 10), data + parity)

    def test_generator_has_the_stated_roots(self):
        for nsym in (1, 2, 7, 32):
            g = generator(nsym)
            self.assertEqual(len(g), nsym + 1)
            self.assertEqual(g[-1], 1)
            self.assertTrue(all(poly_eval(g, EXP[i]) == 0 for i in range(nsym)))

    def test_every_codeword_has_zero_syndromes(self):
        rng = random.Random(1)
        for _ in range(300):
            nsym = rng.randrange(1, 40)
            message = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 256 - nsym)))
            word = encode(message, nsym)
            self.assertEqual(word[: len(message)], message)
            self.assertEqual(len(word), len(message) + nsym)
            self.assertEqual(syndromes(word, nsym), [0] * nsym)

    def test_limits(self):
        self.assertEqual(len(encode(bytes(251), 4)), 255)
        self.assertEqual(len(encode(b"x", 254)), 255)
        for message, nsym in ((bytes(252), 4), (b"", 0), (b"", 255)):
            with self.assertRaises(ValueError):
                encode(message, nsym)


class DecodeTest(unittest.TestCase):
    def test_every_amount_of_damage_within_the_limit_is_repaired(self):
        rng = random.Random(2)
        for _ in range(4000):
            nsym = rng.randrange(1, 17)
            message = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 30)))
            word = encode(message, nsym)
            n = len(word)
            erased = rng.randrange(0, min(nsym, n) + 1)
            errors = rng.randrange(0, min((nsym - erased) // 2, n - erased) + 1)
            positions = rng.sample(range(n), erased + errors)
            erasures, wrong = positions[:erased], positions[erased:]
            # Some erased bytes happen to still be correct.
            touched = [p for p in erasures if rng.random() < 0.8] + wrong
            got, changed = decode(damage(word, touched, rng), nsym, erasures)
            self.assertEqual(got, message)
            self.assertEqual(changed, sorted(touched))

    def test_long_codewords_at_the_limit(self):
        rng = random.Random(3)
        for nsym in (2, 10, 32, 100, 254):
            message = bytes(rng.randrange(256) for _ in range(255 - nsym))
            word = encode(message, nsym)
            for erased in (0, 1, nsym // 2, nsym):
                positions = rng.sample(range(255), erased + (nsym - erased) // 2)
                got, _ = decode(damage(word, positions, rng), nsym, positions[:erased])
                self.assertEqual(got, message, (nsym, erased))

    def test_against_searching_every_codeword(self):
        """Short code, so the right answer can be found by looking at all 65536 codewords."""
        rng = random.Random(4)
        for nsym in (2, 3, 4, 5):
            codewords = [encode(bytes(m), nsym) for m in itertools.product(range(256), repeat=2)]
            n = 2 + nsym
            outcomes = {"repaired": 0, "refused": 0}
            for _ in range(60):
                base = rng.choice(codewords)
                received = damage(base, rng.sample(range(n), rng.randrange(n + 1)), rng)
                erasures = rng.sample(range(n), rng.randrange(nsym + 1))
                kept = [i for i in range(n) if i not in erasures]
                close = [c for c in codewords
                         if 2 * sum(c[i] != received[i] for i in kept) + len(erasures) <= nsym]
                self.assertLessEqual(len(close), 1)
                if close:
                    message, changed = decode(received, nsym, erasures)
                    self.assertEqual(message, close[0][:2])
                    self.assertEqual(changed, [i for i in range(n) if close[0][i] != received[i]])
                    outcomes["repaired"] += 1
                else:
                    with self.assertRaises(Uncorrectable):
                        decode(received, nsym, erasures)
                    outcomes["refused"] += 1
            self.assertGreater(min(outcomes.values()), 5, (nsym, outcomes))

    def test_beyond_the_limit_it_refuses_or_returns_a_codeword_within_the_limit(self):
        rng = random.Random(5)
        refused = miscorrected = 0
        for _ in range(3000):
            nsym = rng.randrange(1, 7)
            message = bytes(rng.randrange(256) for _ in range(rng.randrange(1, 20)))
            word = encode(message, nsym)
            n = len(word)
            count = rng.randrange(min(nsym // 2 + 1, n), n + 1)
            received = damage(word, rng.sample(range(n), count), rng)
            try:
                got, changed = decode(received, nsym)
            except Uncorrectable:
                refused += 1
                continue
            miscorrected += got != message
            self.assertLessEqual(2 * len(changed), nsym)
            repaired = encode(got, nsym)
            self.assertEqual([i for i in range(n) if repaired[i] != received[i]], changed)
        self.assertGreater(refused, 500)
        self.assertGreater(miscorrected, 0)

    def test_locator_with_missing_roots_is_refused_cleanly(self):
        # Without the check on the number of positions found, this word reaches
        # Forney's formula and divides by zero instead of being refused.
        with self.assertRaises(Uncorrectable):
            decode(bytes.fromhex("9f426766d32a"), 6)

    def test_bad_arguments(self):
        word = encode(b"abc", 4)
        for args in ((word, 0), (word, 255), (word, 8), (bytes(256), 4),
                     (word, 4, [7]), (word, 4, [-1]), (word, 4, [1, 1])):
            with self.assertRaises(ValueError) as caught:
                decode(*args)
            self.assertNotIsInstance(caught.exception, Uncorrectable)
        with self.assertRaises(Uncorrectable):
            decode(word, 4, [0, 1, 2, 3, 4])

    def test_input_is_not_modified(self):
        word = bytearray(encode(b"abc", 4))
        word[0] ^= 1
        before = bytes(word)
        self.assertEqual(decode(word, 4), (b"abc", [0]))
        self.assertEqual(bytes(word), before)


class CliTest(unittest.TestCase):
    def test_round_trip_and_exit_codes(self):
        code, out, _ = run("encode", "--nsym", "4", b"hello".hex())
        self.assertEqual(code, 0)
        word = bytearray.fromhex(out.strip())
        self.assertEqual(bytes(word), encode(b"hello", 4))
        word[1] ^= 0xFF
        word[3] = 0
        code, out, err = run("decode", "--nsym", "4", word.hex())
        self.assertEqual((code, out), (0, b"hello".hex() + "\n"))
        self.assertIn("repaired positions: 1,3", err)
        for p in (0, 2, 4):
            word[p] ^= 0x55
        code, out, err = run("decode", "--nsym", "4", word.hex())
        self.assertEqual((code, out), (1, ""))
        self.assertIn("cannot repair", err)
        for args in (("decode", "--nsym", "4", "zz"), ("decode", "--nsym", "0", "00"),
                     ("encode", "--nsym", "4", "00", "--erase", "1"),
                     ("decode", "--nsym", "2", "0000", "--erase", "a"), ("encode", "00")):
            code, out, err = run(*args)
            self.assertEqual((code, out), (2, ""), args)
            self.assertTrue(err)


if __name__ == "__main__":
    unittest.main()
