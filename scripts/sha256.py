#!/usr/bin/env python3
"""SHA-256 and HMAC-SHA-256 written out from FIPS 180-4, for reading rather than speed.

`SHA256` has the same shape as hashlib's objects (`update`, `digest`,
`hexdigest`, `copy`) and can be fed in any number of pieces. `hmac_sha256`
follows RFC 2104. The CLI behaves like `sha256sum`: it prints
`<hex>  <name>` for each file, or for stdin. This is not constant-time and not
fast; use hashlib for real work. Pure stdlib (hashlib is only used by the
tests, as the reference)."""

import argparse
import struct
import sys

# First 32 bits of the fractional parts of the cube roots of the first 64 primes.
K = (
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
)
# First 32 bits of the fractional parts of the square roots of the first 8 primes.
H0 = (0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19)
MASK = 0xFFFFFFFF
BLOCK_SIZE = 64
DIGEST_SIZE = 32


def _rotr(x, n):
    return ((x >> n) | (x << (32 - n))) & MASK


def _compress(state, block):
    """Fold one 64-byte block into the eight-word state."""
    w = list(struct.unpack(">16I", block))
    for i in range(16, 64):
        s0 = _rotr(w[i - 15], 7) ^ _rotr(w[i - 15], 18) ^ (w[i - 15] >> 3)
        s1 = _rotr(w[i - 2], 17) ^ _rotr(w[i - 2], 19) ^ (w[i - 2] >> 10)
        w.append((w[i - 16] + s0 + w[i - 7] + s1) & MASK)
    a, b, c, d, e, f, g, h = state
    for i in range(64):
        s1 = _rotr(e, 6) ^ _rotr(e, 11) ^ _rotr(e, 25)
        ch = (e & f) ^ (~e & MASK & g)
        t1 = (h + s1 + ch + K[i] + w[i]) & MASK
        s0 = _rotr(a, 2) ^ _rotr(a, 13) ^ _rotr(a, 22)
        maj = (a & b) ^ (a & c) ^ (b & c)
        t2 = (s0 + maj) & MASK
        h, g, f, e, d, c, b, a = g, f, e, (d + t1) & MASK, c, b, a, (t1 + t2) & MASK
    return tuple((x + y) & MASK for x, y in zip(state, (a, b, c, d, e, f, g, h)))


class SHA256:
    digest_size = DIGEST_SIZE
    block_size = BLOCK_SIZE
    name = "sha256"

    def __init__(self, data=b""):
        self._state = H0
        self._buffer = b""  # bytes not yet forming a whole block
        self._length = 0  # total bytes fed in
        if data:
            self.update(data)

    def update(self, data):
        if isinstance(data, str):
            raise TypeError("strings must be encoded to bytes before hashing")
        data = bytes(data)
        self._length += len(data)
        data = self._buffer + data
        cut = len(data) - len(data) % BLOCK_SIZE
        state = self._state
        for i in range(0, cut, BLOCK_SIZE):
            state = _compress(state, data[i : i + BLOCK_SIZE])
        self._state = state
        self._buffer = data[cut:]

    def copy(self):
        other = SHA256()
        other._state, other._buffer, other._length = self._state, self._buffer, self._length
        return other

    def digest(self):
        """The hash so far; the object can keep being updated afterwards."""
        # Padding: a 1 bit, zeros up to 56 mod 64, then the length in bits as 8 bytes.
        tail = self._buffer + b"\x80"
        tail += b"\x00" * ((56 - len(tail)) % BLOCK_SIZE)
        tail += struct.pack(">Q", (self._length * 8) & 0xFFFFFFFFFFFFFFFF)
        state = self._state
        for i in range(0, len(tail), BLOCK_SIZE):
            state = _compress(state, tail[i : i + BLOCK_SIZE])
        return struct.pack(">8I", *state)

    def hexdigest(self):
        return self.digest().hex()


def sha256(data=b""):
    return SHA256(data)


def hmac_sha256(key, message):
    """HMAC-SHA-256 (RFC 2104) as bytes."""
    key = bytes(key)
    if len(key) > BLOCK_SIZE:
        key = SHA256(key).digest()
    key = key.ljust(BLOCK_SIZE, b"\x00")
    inner = SHA256(bytes(b ^ 0x36 for b in key))
    inner.update(message)
    outer = SHA256(bytes(b ^ 0x5C for b in key))
    outer.update(inner.digest())
    return outer.digest()


def hash_stream(stream, chunk=1 << 16):
    h = SHA256()
    while True:
        data = stream.read(chunk)
        if not data:
            return h.hexdigest()
        h.update(data)


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="sha256.py",
        description="Print SHA-256 digests of files (or stdin), like sha256sum.",
        epilog="Exit 0 if every file was read, 1 if any could not be, 2 for a usage error.",
    )
    ap.add_argument("files", nargs="*", help="files to hash (default: stdin; '-' also means stdin)")
    args = ap.parse_args(argv)
    status = 0
    for name in args.files or ["-"]:
        try:
            if name == "-":
                digest = hash_stream(sys.stdin.buffer)
            else:
                with open(name, "rb") as f:
                    digest = hash_stream(f)
        except OSError as err:
            print(f"sha256: {name}: {err.strerror or err}", file=sys.stderr)
            status = 1
            continue
        print(f"{digest}  {name}")
    return status


if __name__ == "__main__":
    sys.exit(main())
