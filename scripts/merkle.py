#!/usr/bin/env python3
"""Merkle trees as in RFC 6962 / RFC 9162, with inclusion and consistency proofs."""

import hashlib
import sys


def _h(*parts):
    return hashlib.sha256(b"".join(parts)).digest()


EMPTY_ROOT = hashlib.sha256(b"").digest()


def leaf_hash(data):
    return _h(b"\x00", data)


def node_hash(left, right):
    return _h(b"\x01", left, right)


def _split(n):
    """The largest power of two strictly smaller than n (n >= 2)."""
    return 1 << ((n - 1).bit_length() - 1)


class MerkleTree:
    def __init__(self, leaves=()):
        self.hashes = [leaf_hash(bytes(x)) for x in leaves]
        self._cache = {}

    def __len__(self):
        return len(self.hashes)

    def append(self, data):
        self.hashes.append(leaf_hash(bytes(data)))

    def _mth(self, lo, hi):
        """Hash of the subtree over leaves lo..hi-1."""
        if hi - lo == 0:
            return EMPTY_ROOT
        if hi - lo == 1:
            return self.hashes[lo]
        key = (lo, hi)
        if key not in self._cache:
            k = _split(hi - lo)
            self._cache[key] = node_hash(self._mth(lo, lo + k), self._mth(lo + k, hi))
        return self._cache[key]

    def root(self, size=None):
        size = len(self) if size is None else size
        if not 0 <= size <= len(self):
            raise ValueError("size is outside the tree")
        return self._mth(0, size)

    def inclusion_proof(self, index, size=None):
        """Hashes that connect leaf `index` to the root of the first `size` leaves."""
        size = len(self) if size is None else size
        if not 0 <= size <= len(self):
            raise ValueError("size is outside the tree")
        if not 0 <= index < size:
            raise ValueError("index is outside the tree")
        proof, lo, hi = [], 0, size
        while hi - lo > 1:
            k = _split(hi - lo)
            if index < lo + k:
                proof.append(self._mth(lo + k, hi))
                hi = lo + k
            else:
                proof.append(self._mth(lo, lo + k))
                lo += k
        proof.reverse()
        return proof

    def consistency_proof(self, old_size, new_size=None):
        """Hashes showing the first `old_size` leaves are a prefix of the first `new_size`."""
        new_size = len(self) if new_size is None else new_size
        if not 0 <= old_size <= new_size <= len(self):
            raise ValueError("sizes must satisfy 0 <= old <= new <= len(tree)")
        if old_size in (0, new_size):
            return []
        proof, lo, hi, m, whole = [], 0, new_size, old_size, True
        while True:
            if m == hi - lo:
                if not whole:
                    proof.append(self._mth(lo, hi))
                break
            k = _split(hi - lo)
            if m <= k:
                proof.append(self._mth(lo + k, hi))
                hi = lo + k
            else:
                proof.append(self._mth(lo, lo + k))
                m -= k
                lo += k
                whole = False
        proof.reverse()
        return proof


def verify_inclusion(leaf, index, size, proof, root):
    """True if `leaf` (a leaf hash) sits at `index` in a tree of `size` leaves with this root."""
    if not 0 <= index < size:
        return False
    fn, sn, r = index, size - 1, leaf
    for p in proof:
        if sn == 0:
            return False
        if fn & 1 or fn == sn:
            r = node_hash(p, r)
            if not fn & 1:
                while not fn & 1 and fn != 0:
                    fn >>= 1
                    sn >>= 1
        else:
            r = node_hash(r, p)
        fn >>= 1
        sn >>= 1
    return sn == 0 and r == root


def verify_consistency(old_size, new_size, old_root, new_root, proof):
    """True if a tree with `old_root` is a prefix of the tree with `new_root`."""
    if not 0 <= old_size <= new_size:
        return False
    if old_size == new_size:
        return not proof and old_root == new_root
    if old_size == 0:
        return not proof and old_root == EMPTY_ROOT
    proof = list(proof)
    if old_size & (old_size - 1) == 0:
        proof.insert(0, old_root)
    if not proof:
        return False
    fn, sn = old_size - 1, new_size - 1
    while fn & 1:
        fn >>= 1
        sn >>= 1
    fr = sr = proof[0]
    for c in proof[1:]:
        if sn == 0:
            return False
        if fn & 1 or fn == sn:
            fr = node_hash(c, fr)
            sr = node_hash(c, sr)
            if not fn & 1:
                while not fn & 1 and fn != 0:
                    fn >>= 1
                    sn >>= 1
        else:
            sr = node_hash(sr, c)
        fn >>= 1
        sn >>= 1
    return sn == 0 and fr == old_root and sr == new_root


def read_lines(path):
    if path == "-":
        data = sys.stdin.buffer.read()
    else:
        with open(path, "rb") as handle:
            data = handle.read()
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    return [line[:-1] if line.endswith(b"\r") else line for line in lines]


USAGE = """usage: merkle.py root FILE
       merkle.py prove FILE INDEX
       merkle.py verify ROOT SIZE INDEX LEAF PROOF...
       merkle.py consistency FILE OLD_SIZE
(FILE '-' reads stdin; each line is a leaf; LEAF is the leaf's text; hashes are hex)"""


def main(argv):
    try:
        if len(argv) == 2 and argv[0] == "root":
            tree = MerkleTree(read_lines(argv[1]))
            print(f"size {len(tree)}")
            print(f"root {tree.root().hex()}")
            return 0
        if len(argv) == 3 and argv[0] == "prove":
            tree = MerkleTree(read_lines(argv[1]))
            proof = tree.inclusion_proof(int(argv[2]))  # may raise, so print nothing before it
            print(f"size {len(tree)}")
            print(f"root {tree.root().hex()}")
            for h in proof:
                print(h.hex())
            return 0
        if len(argv) == 3 and argv[0] == "consistency":
            tree = MerkleTree(read_lines(argv[1]))
            old = int(argv[2])
            proof = tree.consistency_proof(old)
            print(f"old root {tree.root(old).hex()}")
            print(f"new root {tree.root().hex()}")
            for h in proof:
                print(h.hex())
            return 0
        if len(argv) >= 5 and argv[0] == "verify":
            root, size, index, leaf = bytes.fromhex(argv[1]), int(argv[2]), int(argv[3]), argv[4]
            proof = [bytes.fromhex(x) for x in argv[5:]]
            if verify_inclusion(leaf_hash(leaf.encode("utf-8")), index, size, proof, root):
                print("valid")
                return 0
            print("invalid")
            return 1
    except (OSError, ValueError) as error:
        print(f"merkle: {error}", file=sys.stderr)
        return 2
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
