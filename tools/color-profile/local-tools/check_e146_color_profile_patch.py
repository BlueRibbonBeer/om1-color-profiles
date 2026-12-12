#!/usr/bin/env python3
"""Verify the generated E146 Color/Mono Profile data-only patch."""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

BASE = 0x60021020
PROFILE_VALUES = [54, 55, 56, 57, 58, 59]
EXPECTED_VALUES = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32, 11,
                   33, 34, 35, 36, 37, 38, 39, 40, 41, 16, 42, 43, 44, 45,
                   46, 47, 48, 49, 50, 51, 52, 53, 61, 62, 63,
                   54, 55, 56, 57, 58, 59, 63]


def off(addr: int) -> int:
    return addr - BASE


def read(image: bytes, addr: int, size: int) -> bytes:
    return image[off(addr):off(addr) + size]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("main", type=Path)
    ap.add_argument("audit", type=Path)
    args = ap.parse_args()
    image = args.main.read_bytes()
    audit = json.loads(args.audit.read_text(encoding="utf-8"))
    metadata = json.loads((args.audit.parent / "e146-color-profiles-minimal-plan.json").read_text(encoding="utf-8"))["metadata"]

    rec_addr = int(metadata["record_table"], 0)
    val_addr = int(metadata["value_table"], 0)
    car_addr = int(metadata["carousel_table"], 0)
    lbl_addr = int(metadata["label_table"], 0)
    av_addr = int(metadata["availability_table"], 0)

    values = list(struct.unpack("<47I", read(image, val_addr, 47 * 4)))
    assert values == EXPECTED_VALUES, values
    assert values[39] == 63 and values[-1] == 63

    for sid, desc in [(111, 0x605FE668), (504, 0x605FE870), (505, 0x605FE884)]:
        rid, key, rp, vp, size, stride = struct.unpack("<HHIIHH", read(image, desc, 16))
        assert (rid, rp, vp, size, stride) == (sid, rec_addr, val_addr, 47 * 64, 64)

    expected_words = {
        54: (11, 0, 1, 0), 55: (11, 0, 2, 0), 56: (11, 0, 3, 0),
        57: (12, 0, 0, 1), 58: (12, 0, 0, 2), 59: (12, 0, 0, 3),
    }
    for index, value in enumerate(PROFILE_VALUES, start=40):
        words = struct.unpack("<4I", read(image, rec_addr + 64 * index, 16))
        assert words == expected_words[value], (value, words)
    assert read(image, rec_addr + 64 * 46, 64) == read(image, rec_addr + 64 * 39, 64)

    group = struct.unpack("<17H", read(image, 0x605A50B6, 34))
    assert group[:7] == (111, 111, 1710, 361, 902, 967, 3200), group[:7]

    carousel = [struct.unpack("<5I", read(image, car_addr + 20 * i, 20)) for i in range(46)]
    assert [r[1] for r in carousel[8:14]] == PROFILE_VALUES
    assert all(r[4] == 865 for r in carousel[8:14])
    for site in (0x611B769B, 0x611B76F8, 0x611B7C4A, 0x611B7C9C, 0x611B7CFB):
        assert struct.unpack("<I", read(image, site, 4))[0] == car_addr
    for site in (0x611B765E, 0x611B7682, 0x611B76D4, 0x611B7C3A, 0x611B7C86):
        assert read(image, site, 1) == bytes([46])

    labels = [struct.unpack("<II", read(image, lbl_addr + 8 * i, 8)) for i in range(73)]
    assert labels[-6:] == [(v, 11189) for v in PROFILE_VALUES]
    availability = [struct.unpack("<IHH", read(image, av_addr + 8 * i, 8)) for i in range(59)]
    assert availability[-6:] == [(v, 865, 0) for v in PROFILE_VALUES]
    assert struct.unpack("<I", read(image, 0x603F3D16, 4))[0] == av_addr
    assert read(image, 0x603F3D28, 1) == bytes([59])

    assert audit["head_preserved"] and audit["main_bytes_changed"] > 0
    print(json.dumps({
        "status": "ok",
        "count": 47,
        "record_table": hex(rec_addr),
        "value_table": hex(val_addr),
        "carousel_table": hex(car_addr),
        "label_table": hex(lbl_addr),
        "availability_table": hex(av_addr),
        "main_bytes_changed": audit["main_bytes_changed"],
    }, indent=2))


if __name__ == "__main__":
    main()
