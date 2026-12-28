#!/usr/bin/env python3
"""BLAKE2b and BLAKE2s (RFC 7693), sequential mode, written out from the spec.

    blake2.py [--alg b|s] [--len N] [--key HEX] [--salt HEX] [--person HEX] [FILE ...]

prints `digest  name` for each file, or for standard input when there are none.
Keyed hashing, salt, personalization and any digest length up to the maximum are
supported. Tree hashing is not. For real work use hashlib.blake2b / blake2s.
"""

import argparse
import sys

IV_B = (
    0x6A09E667F3BCC908, 0xBB67AE8584CAA73B, 0x3C6EF372FE94F82B, 0xA54FF53A5F1D36F1,
    0x510E527FADE682D1, 0x9B05688C2B3E6C1F, 0x1F83D9ABFB41BD6B, 0x5BE0CD19137E2179,
)
IV_S = (
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
)
SIGMA = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15),
    (14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3),
    (11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4),
    (7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8),
    (9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13),
    (2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9),
    (12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11),
    (13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10),
    (6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5),
    (10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0),
)

# word bits, rounds, rotations, block size, max digest, max key, salt size, person size
PARAMS = {
    "b": dict(w=64, rounds=12, rot=(32, 24, 16, 63), block=128, out=64, key=64, salt=16, person=16, iv=IV_B),
    "s": dict(w=32, rounds=10, rot=(16, 12, 8, 7), block=64, out=32, key=32, salt=8, person=8, iv=IV_S),
}


class Blake2:
    def __init__(self, data=b"", *, alg="b", digest_size=None, key=b"", salt=b"", person=b""):
        if alg not in PARAMS:
            raise ValueError("alg must be 'b' or 's'")
        p = self._p = PARAMS[alg]
        if digest_size is None:
            digest_size = p["out"]
        if not 1 <= digest_size <= p["out"]:
            raise ValueError(f"digest_size must be 1..{p['out']}")
        if len(key) > p["key"]:
            raise ValueError(f"key is longer than {p['key']} bytes")
        if len(salt) > p["salt"] or len(person) > p["person"]:
            raise ValueError("salt or person is too long")
        self.alg = alg
        self.digest_size = digest_size
        self.block_size = p["block"]
        self._mask = (1 << p["w"]) - 1
        h = list(p["iv"])
        h[0] ^= 0x01010000 ^ (len(key) << 8) ^ digest_size
        wb = p["w"] // 8
        salt = bytes(salt).ljust(p["salt"], b"\0")
        person = bytes(person).ljust(p["person"], b"\0")
        h[4] ^= int.from_bytes(salt[:wb], "little")
        h[5] ^= int.from_bytes(salt[wb:], "little")
        h[6] ^= int.from_bytes(person[:wb], "little")
        h[7] ^= int.from_bytes(person[wb:], "little")
        self._h = h
        self._t = 0
        self._buf = b""
        self._done = False
        if key:
            self._buf = bytes(key).ljust(self.block_size, b"\0")
        if data:
            self.update(data)

    def _compress(self, block, last):
        p = self._p
        mask, (r1, r2, r3, r4), w = self._mask, p["rot"], p["w"]
        m = [int.from_bytes(block[i:i + w // 8], "little") for i in range(0, self.block_size, w // 8)]
        v = self._h + list(p["iv"])
        v[12] ^= self._t & mask
        v[13] ^= self._t >> w
        if last:
            v[14] ^= mask

        def rotr(x, n):
            return ((x >> n) | (x << (w - n))) & mask

        def g(a, b, c, d, x, y):
            v[a] = (v[a] + v[b] + x) & mask
            v[d] = rotr(v[d] ^ v[a], r1)
            v[c] = (v[c] + v[d]) & mask
            v[b] = rotr(v[b] ^ v[c], r2)
            v[a] = (v[a] + v[b] + y) & mask
            v[d] = rotr(v[d] ^ v[a], r3)
            v[c] = (v[c] + v[d]) & mask
            v[b] = rotr(v[b] ^ v[c], r4)

        for i in range(p["rounds"]):
            s = SIGMA[i % 10]
            g(0, 4, 8, 12, m[s[0]], m[s[1]])
            g(1, 5, 9, 13, m[s[2]], m[s[3]])
            g(2, 6, 10, 14, m[s[4]], m[s[5]])
            g(3, 7, 11, 15, m[s[6]], m[s[7]])
            g(0, 5, 10, 15, m[s[8]], m[s[9]])
            g(1, 6, 11, 12, m[s[10]], m[s[11]])
            g(2, 7, 8, 13, m[s[12]], m[s[13]])
            g(3, 4, 9, 14, m[s[14]], m[s[15]])
        self._h = [self._h[i] ^ v[i] ^ v[i + 8] for i in range(8)]

    def update(self, data):
        if self._done:
            raise ValueError("cannot update after digest()")
        self._buf += bytes(data)
        # Keep the final block (even a full one) back: it must be compressed with the last flag.
        while len(self._buf) > self.block_size:
            self._t += self.block_size
            self._compress(self._buf[:self.block_size], False)
            self._buf = self._buf[self.block_size:]

    def digest(self):
        if not self._done:
            self._t += len(self._buf)
            self._compress(self._buf.ljust(self.block_size, b"\0"), True)
            self._buf = b""
            self._done = True
        wb = self._p["w"] // 8
        return b"".join(x.to_bytes(wb, "little") for x in self._h)[:self.digest_size]

    def hexdigest(self):
        return self.digest().hex()

    def copy(self):
        c = object.__new__(Blake2)
        c.__dict__.update(self.__dict__)
        c._h = list(self._h)
        return c


def blake2b(data=b"", **kw):
    return Blake2(data, alg="b", **kw)


def blake2s(data=b"", **kw):
    return Blake2(data, alg="s", **kw)


def _hex(text):
    try:
        return bytes.fromhex(text)
    except ValueError:
        raise argparse.ArgumentTypeError("not hex: " + text)


def main(argv=None):
    ap = argparse.ArgumentParser(description="BLAKE2b / BLAKE2s")
    ap.add_argument("--alg", choices=["b", "s"], default="b")
    ap.add_argument("--len", type=int, dest="length", help="digest length in bytes")
    ap.add_argument("--key", type=_hex, default=b"")
    ap.add_argument("--salt", type=_hex, default=b"")
    ap.add_argument("--person", type=_hex, default=b"")
    ap.add_argument("files", nargs="*")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    status = 0
    for name in a.files or ["-"]:
        try:
            h = Blake2(alg=a.alg, digest_size=a.length, key=a.key, salt=a.salt, person=a.person)
            f = sys.stdin.buffer if name == "-" else open(name, "rb")
            try:
                while True:
                    chunk = f.read(65536)
                    if not chunk:
                        break
                    h.update(chunk)
            finally:
                if f is not sys.stdin.buffer:
                    f.close()
        except ValueError as e:
            print(f"blake2: {e}", file=sys.stderr)
            return 2
        except OSError as e:
            print(f"blake2: {name}: {e.strerror}", file=sys.stderr)
            status = 1
            continue
        print(f"{h.hexdigest()}  {name}")
    return status


if __name__ == "__main__":
    sys.exit(main())
