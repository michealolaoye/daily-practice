#!/usr/bin/env python3
"""Reed-Solomon error correction over GF(256), with errors and erasures.

The field is GF(2^8) with x^8 + x^4 + x^3 + x^2 + 1 (0x11d), the generator is 2
and the first root of the code is 2^0, which is what QR codes use.

A codeword is the message followed by `nsym` parity bytes, at most 255 bytes in
all. It can be repaired when 2 * errors + erasures <= nsym, where an erasure is a
damaged byte whose position is known.

    reedsolomon.py encode --nsym N HEX
    reedsolomon.py decode --nsym N HEX [--erase 0,5,9]
"""

import argparse
import sys

# Powers of the generator, twice over so that multiplying needs no "% 255".
EXP = [0] * 510
LOG = [0] * 256
_value = 1
for _power in range(255):
    EXP[_power] = EXP[_power + 255] = _value
    LOG[_value] = _power
    _value <<= 1
    if _value & 0x100:
        _value ^= 0x11D


class Uncorrectable(ValueError):
    """There is more damage than the parity can repair."""


def mul(a, b):
    return EXP[LOG[a] + LOG[b]] if a and b else 0


def div(a, b):
    if not b:
        raise ZeroDivisionError("division by zero in GF(256)")
    return EXP[LOG[a] - LOG[b] + 255] if a else 0


# Polynomials below are lists of coefficients, lowest degree first.

def poly_mul(p, q):
    out = [0] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] ^= mul(a, b)
    return out


def poly_eval(p, x):
    result = 0
    for coefficient in reversed(p):
        result = mul(result, x) ^ coefficient
    return result


def _check_nsym(nsym):
    if not 1 <= nsym <= 254:
        raise ValueError("nsym must be between 1 and 254")


def generator(nsym):
    """The polynomial with roots 2^0 .. 2^(nsym-1)."""
    g = [1]
    for i in range(nsym):
        g = poly_mul(g, [EXP[i], 1])
    return g


def encode(message, nsym):
    """Return the message followed by nsym parity bytes."""
    _check_nsym(nsym)
    message = bytes(message)
    if len(message) + nsym > 255:
        raise ValueError("a codeword is at most 255 bytes")
    # Long division by the generator; the remainder is the parity.
    divisor = generator(nsym)[::-1]  # highest degree first, leading 1
    work = bytearray(message) + bytearray(nsym)
    for i in range(len(message)):
        factor = work[i]
        if factor:
            for j in range(1, len(divisor)):
                work[i + j] ^= mul(divisor[j], factor)
    return message + bytes(work[len(message):])


def syndromes(word, nsym):
    """The word evaluated at every root of the generator; all zero for a codeword."""
    out = []
    for i in range(nsym):
        root, total = EXP[i], 0
        for byte in word:  # the first byte is the highest coefficient
            total = mul(total, root) ^ byte
        out.append(total)
    return out


def _error_locator(synd, erasure_locator, erasures):
    """Berlekamp-Massey, started from the erasures that are already known."""
    current = erasure_locator[:]
    previous = erasure_locator[:]
    length = erasures
    for r in range(erasures + 1, len(synd) + 1):
        delta = 0
        for i, coefficient in enumerate(current[:r]):
            delta ^= mul(coefficient, synd[r - 1 - i])
        previous = [0] + previous
        if delta == 0:
            continue
        size = max(len(current), len(previous))
        updated = current + [0] * (size - len(current))
        for i, coefficient in enumerate(previous):
            updated[i] ^= mul(delta, coefficient)
        if 2 * length <= r - 1 + erasures:
            previous = [div(c, delta) for c in current]
            length = r + erasures - length
        current = updated
    while len(current) > 1 and current[-1] == 0:
        current.pop()
    return current, length


def decode(word, nsym, erasures=()):
    """Repair a received word.

    Returns (message, positions), where positions lists the bytes that were
    changed, parity included. Raises Uncorrectable if no codeword is close
    enough. Damage far beyond the limit can land near a different codeword, and
    then that one is returned: no decoder can tell.
    """
    _check_nsym(nsym)
    word = bytearray(word)
    n = len(word)
    if not nsym <= n <= 255:
        raise ValueError("a received word is between nsym and 255 bytes")
    erasures = list(erasures)
    if len(set(erasures)) != len(erasures):
        raise ValueError("an erasure position is repeated")
    if any(not 0 <= p < n for p in erasures):
        raise ValueError("an erasure position is outside the word")
    if len(erasures) > nsym:
        raise Uncorrectable("more erasures than parity bytes")

    synd = syndromes(word, nsym)
    changed = []
    if any(synd):
        # Byte p is the coefficient of x^(n-1-p), so its locator is 2^(n-1-p).
        erasure_locator = [1]
        for p in erasures:
            erasure_locator = poly_mul(erasure_locator, [1, EXP[n - 1 - p]])
        locator, length = _error_locator(synd, erasure_locator, len(erasures))
        if len(locator) - 1 != length or 2 * length - len(erasures) > nsym:
            raise Uncorrectable("too many errors")

        positions = [p for p in range(n) if poly_eval(locator, EXP[255 - (n - 1 - p)]) == 0]
        if len(positions) != length:
            raise Uncorrectable("the error positions are not inside the word")

        # Forney's formula for the size of each error.
        evaluator = poly_mul(synd, locator)[:nsym]
        derivative = [c if i % 2 == 0 else 0 for i, c in enumerate(locator[1:])]
        for p in positions:
            x = EXP[n - 1 - p]
            inverse = EXP[255 - (n - 1 - p)]
            magnitude = mul(x, div(poly_eval(evaluator, inverse), poly_eval(derivative, inverse)))
            if magnitude:
                word[p] ^= magnitude
                changed.append(p)
        if any(syndromes(word, nsym)):
            raise Uncorrectable("the repaired word is still not a codeword")
    return bytes(word[: n - nsym]), changed


def main(argv=None):
    parser = argparse.ArgumentParser(prog="reedsolomon.py", description="Reed-Solomon over GF(256).")
    parser.add_argument("command", choices=["encode", "decode"])
    parser.add_argument("data", help="bytes written in hex")
    parser.add_argument("--nsym", type=int, required=True, help="number of parity bytes")
    parser.add_argument("--erase", default="", help="comma separated positions known to be damaged")
    args = parser.parse_args(argv)
    try:
        data = bytes.fromhex(args.data)
        erasures = [int(p) for p in args.erase.split(",")] if args.erase else []
        if args.command == "encode":
            if erasures:
                raise ValueError("--erase only makes sense when decoding")
            print(encode(data, args.nsym).hex())
        else:
            message, changed = decode(data, args.nsym, erasures)
            print(message.hex())
            if changed:
                print("repaired positions: " + ",".join(map(str, changed)), file=sys.stderr)
    except Uncorrectable as error:
        print(f"reedsolomon.py: cannot repair: {error}", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"reedsolomon.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
