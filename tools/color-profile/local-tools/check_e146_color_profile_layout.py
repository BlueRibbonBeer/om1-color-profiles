#!/usr/bin/env python3
"""Validate the E146 Color/Mono Profile data-layout assumptions.

This reads only a descrambled main block. It deliberately refuses any drift
before a patch generator is allowed to consume the address map.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

BASE = 0x60021020
EXPECTED_SHA256 = "d21d4b5ca8f2382796ad2e8835e292e1e240057af115c3eb48aefbd60670bc84"
DB = 0x605FE3FC
NREC = 1607
REC_SIZE = 20
DESC_IDS = (111, 504, 505)
EXPECTED_VALUES = [
    7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32, 11,
    33, 34, 35, 36, 37, 38, 39, 40, 41, 16, 42, 43, 44, 45,
    46, 47, 48, 49, 50, 51, 52, 53, 61, 62, 63,
]
CAROUSEL = 0x61506C28
CAROUSEL_STRIDE = 20
GROUP_111 = 0x605A50B6


def off(addr: int) -> int:
    return addr - BASE


def record_for(image: bytes, sid: int) -> dict:
    matches = []
    for index in range(NREC):
        p = off(DB) + REC_SIZE * index
        rid, key = struct.unpack_from("<HH", image, p)
        if rid != sid:
            continue
        records, values = struct.unpack_from("<II", image, p + 4)
        size, stride = struct.unpack_from("<HH", image, p + 12)
        matches.append({
            "index": index, "addr": DB + REC_SIZE * index, "key": key,
            "records": records, "values": values, "size": size,
            "stride": stride, "type": image[p + 17],
        })
    if len(matches) != 1:
        raise ValueError(f"setting {sid}: expected one descriptor, found {len(matches)}")
    return matches[0]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("main", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()

    image = args.main.read_bytes()
    got = hashlib.sha256(image).hexdigest()
    if got != EXPECTED_SHA256:
        raise ValueError(f"main sha256 {got}, expected {EXPECTED_SHA256}")

    desc = {sid: record_for(image, sid) for sid in DESC_IDS}
    for sid, row in desc.items():
        if row["size"] != 40 * 64 or row["stride"] != 64:
            raise ValueError(f"setting {sid}: unexpected table shape {row['size']}/{row['stride']}")

    record_blobs = [image[off(desc[sid]["records"]):off(desc[sid]["records"]) + 40 * 64] for sid in DESC_IDS]
    value_blobs = [image[off(desc[sid]["values"]):off(desc[sid]["values"]) + 40 * 4] for sid in DESC_IDS]
    if not (record_blobs[0] == record_blobs[1] == record_blobs[2]):
        raise ValueError("111/504/505 record tables are not identical")
    if not (value_blobs[0] == value_blobs[1] == value_blobs[2]):
        raise ValueError("111/504/505 value tables are not identical")

    values = list(struct.unpack("<40I", value_blobs[0]))
    if values != EXPECTED_VALUES:
        raise ValueError(f"unexpected mode values: {values}")
    if any(v in values for v in range(54, 60)) or values[-1] != 63:
        raise ValueError("profile IDs are not hidden as expected, or sentinel moved")

    carousel = []
    for index in range(40):
        p = off(CAROUSEL) + CAROUSEL_STRIDE * index
        carousel.append(struct.unpack_from("<5I", image, p))
    if [row[1] for row in carousel] != values:
        raise ValueError("carousel value order differs from setting 111 values")

    group = struct.unpack_from("<17H", image, off(GROUP_111))
    if group[:5] != (111, 111, 1710, 361, 3200):
        raise ValueError(f"unexpected group-111 prefix: {group[:5]}")

    result = {
        "main_sha256": got,
        "descriptors": desc,
        "values": values,
        "hidden_profile_ids": list(range(54, 60)),
        "carousel": {
            "addr": f"0x{CAROUSEL:08x}",
            "count": len(carousel),
            "first": list(carousel[0]),
            "last": list(carousel[-1]),
        },
        "group_111": {"addr": f"0x{GROUP_111:08x}", "words": list(group)},
        "free_after_sharing": [
            [f"0x{desc[504]['records']:08x}", f"0x{desc[505]['records'] + 40 * 64:08x}"],
            [f"0x{desc[111]['records']:08x}", f"0x{desc[111]['records'] + 40 * 64:08x}"],
        ],
    }
    text = json.dumps(result, indent=2) + "\n"
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
