"""Merkle commitment over ledger entries (F6, SUG-64). Pure: no DB, clock or network.

Rules (bb-merkle-v1):
* leaf  = SHA-256(0x00 ‖ salt ‖ canonical JSON of the entry)  — canonical = sorted keys, no spaces, UTF-8
* node  = SHA-256(0x01 ‖ left ‖ right)   — the 0x00/0x01 prefixes keep a leaf from posing as a node
* a level with an odd number of nodes duplicates its last node
* the root of zero leaves is SHA-256 of the empty string

This is a commitment, not zero-knowledge: it fixes WHICH entries the answers were computed
over, so they cannot be swapped later; it does not prove the entries are true."""
from __future__ import annotations

import hashlib
import json

ALGORITHM = "bb-merkle-v1"


def _h(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def leaf(salt: bytes, entry: dict) -> bytes:
    body = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return _h(b"\x00" + salt + body)


def _node(left: bytes, right: bytes) -> bytes:
    return _h(b"\x01" + left + right)


def _up(level: list[bytes]) -> list[bytes]:
    if len(level) % 2:
        level = [*level, level[-1]]
    return [_node(level[i], level[i + 1]) for i in range(0, len(level), 2)]


def root(leaves: list[bytes]) -> bytes:
    if not leaves:
        return _h(b"")
    level = list(leaves)
    while len(level) > 1:
        level = _up(level)
    return level[0]


def proof(leaves: list[bytes], index: int) -> list[tuple[bytes, bool]]:
    """Siblings from the leaf up; the bool is True when the sibling sits on the left."""
    if not 0 <= index < len(leaves):
        raise IndexError(index)
    path, level = [], list(leaves)
    while len(level) > 1:
        padded = level + [level[-1]] if len(level) % 2 else level
        sib = index ^ 1
        path.append((padded[sib], sib < index))
        level, index = _up(level), index // 2
    return path


def verify(leaf_hash: bytes, path: list[tuple[bytes, bool]], expected_root: bytes) -> bool:
    h = leaf_hash
    for sibling, is_left in path:
        h = _node(sibling, h) if is_left else _node(h, sibling)
    return h == expected_root
