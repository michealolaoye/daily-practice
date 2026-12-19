# merkle.py

Merkle trees as in RFC 6962 (Certificate Transparency) and RFC 9162: the root,
inclusion proofs ("this leaf is in the tree") and consistency proofs ("the old
tree is a prefix of the new one"), and the verifiers for both. SHA-256, pure
stdlib.

## Why

An append-only log you do not have to trust is one of the nicest ideas in
applied hashing. The part I could not have written from memory was the
verification algorithm, which walks two numbers (`fn`, `sn`) up the tree.
Testing every proof for every tree size, and every single way to damage one,
was the way to make myself believe it.

## API

```python
from merkle import MerkleTree, leaf_hash, verify_inclusion, verify_consistency

t = MerkleTree([b"alpha", b"beta", b"gamma"])
root = t.root()
proof = t.inclusion_proof(1)
verify_inclusion(leaf_hash(b"beta"), 1, len(t), proof, root)       # True

t.append(b"delta")
cp = t.consistency_proof(3)                                        # old size 3
verify_consistency(3, 4, root, t.root(), cp)                       # True
```

- Leaves are hashed as `SHA-256(0x00 || data)`, inner nodes as
  `SHA-256(0x01 || left || right)`, the empty tree as `SHA-256("")`.
- The tree splits at the largest power of two smaller than the size, so it is not
  padded. `root(size)` and the proof functions accept earlier sizes too.
- Out-of-range arguments raise `ValueError`; the verifiers return `False`.
- A proof does **not** commit to the tree size. A proof for leaf 0 of a 3 leaf tree
  also verifies as "leaf 0 of 4 leaves" against the same root, because the
  verifier cannot tell a leaf hash from a subtree hash. Take the size from a
  trusted signed tree head. A test records this.

## CLI usage

```
merkle.py root FILE
merkle.py prove FILE INDEX
merkle.py verify ROOT SIZE INDEX LEAF PROOF...
merkle.py consistency FILE OLD_SIZE
```

Each line of `FILE` is a leaf (a trailing `\r` is dropped). `LEAF` is the text of the leaf. Hashes are hex.

## Real example

```
$ python scripts/merkle.py prove log.txt 2          # lines: alpha beta gamma delta epsilon
size 5
root 4fadaf65230be6227c00da655ea088f1038a3b3443350b3e6cf7062f2e03963a
5c7117fb...cdc5
983cb57c...6b4b
bf36e59f...5b51

$ python scripts/merkle.py verify 4fadaf65... 5 2 gamma 5c7117fb... 983cb57c... bf36e59f...
valid
$ python scripts/merkle.py verify 4fadaf65... 5 2 gammA 5c7117fb... 983cb57c... bf36e59f...
invalid
```

A million leaves: about 1.7 s to hash and compute the root, then a proof in about
0.1 ms (20 hashes).

## Exit codes

- `0` - done, or the proof is valid.
- `1` - the proof is invalid.
- `2` - unreadable file, index or size out of range, bad hex or a usage error.

## Design notes

- **Two prefixes.** The `0x00` and `0x01` bytes make a leaf hash and a node hash
  different kinds of thing, so a leaf cannot be passed off as an inner node.
- **Proofs built top-down.** Walk from the root toward the leaf; at each step
  record the hash of the half not taken, then reverse the list to run bottom-up.
- **Consistency proof.** When the old size is a power of two the old root is
  itself a subtree, so the verifier is given it separately; otherwise it is
  rebuilt from the proof. The verifier computes the old and new roots together
  and both must match.
- **Cached subtree hashes** (keyed by range) so asking for many proofs does not
  redo the hashing.

## Running the tests

```
python -I tests/test_merkle.py
```

22 tests, about 1 s. Roots for 0 to 129 leaves are compared with a different
construction (pair neighbours level by level, carry the odd one up), and the
hashes are also written out by hand with plain `hashlib` for two and three
leaves. Two known values are checked: the empty tree and the leaf hash of the
empty string. Every inclusion proof for every leaf in trees up to 40 leaves
verifies; every proof for older sizes verifies; every consistency proof between
every pair of sizes up to 40 verifies. Damage is tried one thing at a time: a
changed leaf, root, index, a flipped bit in each proof hash, an extra or missing
hash, and (for consistency) a changed old or new root or size. A rewritten
history cannot produce a valid consistency proof. Random growth to 200 leaves and
a 20,000 leaf tree, then the CLI.

Mutation checks: dropping the leaf prefix, wrong order in a verifier hash,
skipping the final `sn == 0` check, not prepending the old root, not checking
either root, and a wrong split all fail tests (the last by hanging). Dropping
the `0x01` node prefix first survived, because my reference used the same
`node_hash`; the hand-written `hashlib` test now catches it. Removing the early
`if sn == 0` exit in `verify_inclusion` changes nothing, as an extra proof hash
changes the result anyway; it is only a shortcut.
