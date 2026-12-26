#!/usr/bin/env python3
"""scrypt (RFC 7914): a password hash that is expensive in memory as well as time.

The Salsa20/8 core, BlockMix and ROMix are written out here. Only PBKDF2-HMAC-SHA256,
the outer layer, comes from hashlib. Pure Python is slow: the usual N = 16384,
r = 8 takes many seconds, so use hashlib.scrypt for anything real.

    printf %s PASSWORD | scrypt.py SALT_HEX [--n 1024] [--r 8] [--p 1] [--len 32]

prints the derived key in hex. The password is read from standard input, exactly
as given, so it does not show up in the process list.
"""

import argparse
import hashlib
import struct
import sys

MASK = 0xFFFFFFFF


def _rotl(v, n):
    return ((v << n) & MASK) | (v >> (32 - n))


def salsa20_8(words):
    """The Salsa20/8 core on 16 little-endian words; returns 16 new words."""
    x = list(words)
    for _ in range(4):
        # Columns, then rows: eight quarter rounds per double round.
        for a, b, c, d in ((0, 4, 8, 12), (5, 9, 13, 1), (10, 14, 2, 6), (15, 3, 7, 11),
                           (0, 1, 2, 3), (5, 6, 7, 4), (10, 11, 8, 9), (15, 12, 13, 14)):
            x[b] ^= _rotl((x[a] + x[d]) & MASK, 7)
            x[c] ^= _rotl((x[b] + x[a]) & MASK, 9)
            x[d] ^= _rotl((x[c] + x[b]) & MASK, 13)
            x[a] ^= _rotl((x[d] + x[c]) & MASK, 18)
    return [(x[i] + words[i]) & MASK for i in range(16)]


def block_mix(blocks):
    """BlockMix: a list of 2r blocks of 16 words in, the same shape out."""
    x = blocks[-1]
    mixed = []
    for block in blocks:
        x = salsa20_8([a ^ b for a, b in zip(x, block)])
        mixed.append(x)
    return mixed[0::2] + mixed[1::2]


def ro_mix(data, n, r):
    """ROMix on 128 * r bytes: fill a table of n states, then read it back in a data-dependent order."""
    words = struct.unpack("<%dI" % (32 * r), data)
    x = [list(words[16 * i : 16 * i + 16]) for i in range(2 * r)]
    table = []
    for _ in range(n):
        table.append(x)
        x = block_mix(x)
    for _ in range(n):
        last = x[-1]
        j = (last[0] | (last[1] << 32)) % n  # the first 64 bits of the last block
        x = block_mix([[a ^ b for a, b in zip(p, q)] for p, q in zip(x, table[j])])
    return struct.pack("<%dI" % (32 * r), *[w for block in x for w in block])


def scrypt(password, salt, n, r, p, dklen=64, maxmem=32 * 1024 * 1024):
    password, salt = bytes(password), bytes(salt)
    if n < 2 or n & (n - 1):
        raise ValueError("n must be a power of two, at least 2")
    if r < 1 or p < 1:
        raise ValueError("r and p must be at least 1")
    if r * p >= 2**30:
        raise ValueError("r * p must be below 2**30")
    if not 1 <= dklen <= (2**32 - 1) * 32:
        raise ValueError("dklen is out of range")
    if 128 * r * (n + 1) > maxmem:
        raise ValueError("this needs more than maxmem bytes")
    chunk = 128 * r
    mixed = hashlib.pbkdf2_hmac("sha256", password, salt, 1, p * chunk)
    mixed = b"".join(ro_mix(mixed[i : i + chunk], n, r) for i in range(0, p * chunk, chunk))
    return hashlib.pbkdf2_hmac("sha256", password, mixed, 1, dklen)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="scrypt.py", description="Derive a key with scrypt.")
    parser.add_argument("salt", help="the salt, in hex")
    parser.add_argument("--n", type=int, default=1024)
    parser.add_argument("--r", type=int, default=8)
    parser.add_argument("--p", type=int, default=1)
    parser.add_argument("--len", type=int, default=32, dest="length")
    options = parser.parse_args(argv)
    try:
        salt = bytes.fromhex(options.salt)
        password = sys.stdin.buffer.read()
        print(scrypt(password, salt, options.n, options.r, options.p, options.length).hex())
    except ValueError as error:
        print(f"scrypt.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
