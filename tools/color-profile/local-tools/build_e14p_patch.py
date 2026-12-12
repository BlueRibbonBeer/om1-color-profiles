#!/usr/bin/env python3
"""Apply audited runtime-address edits to the flashable E14P base container.

The OM-1 updater accepted the source only when the whole 32-byte block head,
including version 0x1900, remained unchanged. This builder therefore changes
only the descrambled main body and the main block tail checksum.

Edit file schema:

  {
    "image_base": "0x60021020",
    "input_main_sha256": "...",
    "edits": [
      {"addr": "0x60123456", "expect": "aabb", "new": "ccdd", "why": "..."}
    ]
  }
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

HEAD = 32
SIGS = (b"OE", b"OM", b"OA", b"OL")
PERM = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15]
XOR_FF = bytes(i ^ 0xFF for i in range(256))


def descramble(body: bytes) -> bytes:
    out = bytearray(body)
    n = len(body) - len(body) % 16
    for k, p in enumerate(PERM):
        out[k:n:16] = body[p:n:16].translate(XOR_FF)
    return bytes(out)


def scramble(body: bytes) -> bytes:
    out = bytearray(body)
    n = len(body) - len(body) % 16
    for k, p in enumerate(PERM):
        out[p:n:16] = body[k:n:16].translate(XOR_FF)
    return bytes(out)


def sum32(data: bytes | bytearray) -> int:
    n = len(data) - len(data) % 4
    return sum(v[0] for v in struct.iter_unpack("<I", memoryview(data)[:n])) & 0xFFFFFFFF


def parse_blocks(raw: bytes) -> list[dict]:
    blocks = []
    off = 0
    while off + 64 <= len(raw):
        head = raw[off:off + HEAD]
        if head[:2] not in SIGS:
            break
        load, length = struct.unpack_from("<II", head, 8)
        version, flags = struct.unpack_from("<HxxH", head, 0x10)
        tail_off = off + HEAD + length
        if tail_off + HEAD > len(raw):
            raise ValueError(f"block at {off:#x} overruns file")
        encoded = raw[off + HEAD:tail_off]
        tail = raw[tail_off:tail_off + HEAD]
        body = descramble(encoded) if flags else encoded
        total = (sum32(head) + sum32(body) + sum32(tail)) & 0xFFFFFFFF
        blocks.append({
            "off": off, "head": head, "tail": tail, "tail_off": tail_off,
            "load": load, "length": length, "version": version,
            "flags": flags, "encoded": encoded, "body": body,
            "checksum_ok": total == 0,
        })
        off = tail_off + HEAD
    if off != len(raw):
        raise ValueError(f"container parsed to {off:#x}, file is {len(raw):#x}")
    return blocks


def number(value: int | str) -> int:
    return value if isinstance(value, int) else int(value, 0)


def apply_edits(body: bytes, plan: dict) -> tuple[bytes, list[dict]]:
    image_base = number(plan["image_base"])
    patched = bytearray(body)
    ranges: list[tuple[int, int]] = []
    audit = []
    for row in plan["edits"]:
        addr = number(row["addr"])
        old = bytes.fromhex(row["expect"])
        new = bytes.fromhex(row["new"])
        if len(old) != len(new):
            raise ValueError(f"{addr:#x}: edit changes length")
        off = addr - image_base
        if off < 0 or off + len(old) > len(patched):
            raise ValueError(f"{addr:#x}: outside main block")
        actual = bytes(patched[off:off + len(old)])
        if actual != old:
            raise ValueError(f"{addr:#x}: expected {old.hex()}, got {actual.hex()}")
        lo, hi = off, off + len(old)
        for x, y in ranges:
            if lo < y and x < hi:
                raise ValueError(f"{addr:#x}: overlaps another edit")
        ranges.append((lo, hi))
        patched[lo:hi] = new
        audit.append({"addr": f"0x{addr:08x}", "old": old.hex(), "new": new.hex(), "why": row.get("why", "")})
    return bytes(patched), audit


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    ap.add_argument("plan", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--main-output", required=True, type=Path)
    ap.add_argument("--audit-output", required=True, type=Path)
    args = ap.parse_args()

    raw = args.input.read_bytes()
    blocks = parse_blocks(raw)
    if len(blocks) != 6 or not all(b["checksum_ok"] for b in blocks):
        raise ValueError("input is not the expected six-block, checksum-clean container")
    main_block = blocks[0]
    if main_block["flags"] != 0x0100 or main_block["load"] != 0x50000000:
        raise ValueError("first block is not the E143-family main block")
    if main_block["version"] != 0x1900:
        raise ValueError(f"refusing to change a base whose head version is {main_block['version']:#06x}")

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    got = hashlib.sha256(main_block["body"]).hexdigest()
    want = plan["input_main_sha256"]
    if got != want:
        raise ValueError(f"main sha256 {got}, plan expects {want}")
    patched, audit = apply_edits(main_block["body"], plan)

    head = main_block["head"]
    tail0 = bytearray(main_block["tail"])
    struct.pack_into("<I", tail0, 0x1C, 0)
    checksum = (-(sum32(head) + sum32(patched) + sum32(tail0))) & 0xFFFFFFFF
    tail = bytes(tail0[:0x1C]) + struct.pack("<I", checksum)

    out = bytearray(raw)
    off = main_block["off"]
    out[off:off + HEAD] = head
    out[off + HEAD:main_block["tail_off"]] = scramble(patched)
    out[main_block["tail_off"]:main_block["tail_off"] + HEAD] = tail

    verify = parse_blocks(bytes(out))
    if not all(b["checksum_ok"] for b in verify):
        raise ValueError("output checksum verification failed")
    if verify[0]["head"] != main_block["head"]:
        raise ValueError("main block head changed")
    for before, after in zip(blocks[1:], verify[1:]):
        lo, hi = before["off"], before["tail_off"] + HEAD
        if raw[lo:hi] != bytes(out[lo:hi]):
            raise ValueError(f"non-main block at {lo:#x} changed")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.main_output.parent.mkdir(parents=True, exist_ok=True)
    args.audit_output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(bytes(out))
    args.main_output.write_bytes(patched)

    changed = sum(a != b for a, b in zip(main_block["body"], patched))
    report = {
        "input": str(args.input),
        "input_file_sha256": hashlib.sha256(raw).hexdigest(),
        "input_main_sha256": got,
        "output_file_sha256": hashlib.sha256(out).hexdigest(),
        "output_main_sha256": hashlib.sha256(patched).hexdigest(),
        "head_preserved": True,
        "main_bytes_changed": changed,
        "edit_count": len(audit),
        "edits": audit,
    }
    args.audit_output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("output_file_sha256", "output_main_sha256", "main_bytes_changed", "edit_count")}, indent=2))


if __name__ == "__main__":
    main()
