#!/usr/bin/env python3
"""Analyze E146 picture-mode rule clauses against setting 111 value order."""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

BASE = 0x60021020
RULES = 0x605C8C6C
NRULES = 343
VALUES = [7, 0, 1, 2, 5, 3, 6, 28, 21, 29, 30, 9, 31, 32, 11,
          33, 34, 35, 36, 37, 38, 39, 40, 41, 16, 42, 43, 44, 45,
          46, 47, 48, 49, 50, 51, 52, 53, 61, 62, 63]


def off(addr: int) -> int:
    return addr - BASE


def read(image: bytes, addr: int, size: int) -> bytes:
    p = off(addr)
    if p < 0 or p + size > len(image):
        raise ValueError(f"read {addr:#x}+{size} outside image")
    return image[p:p + size]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("main", type=Path)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    image = args.main.read_bytes()
    matches = []
    rule_15227 = []
    for index in range(NRULES):
        addr = RULES + 20 * index
        rid, unknown, ptr, count = struct.unpack("<HHIH", read(image, addr, 10))
        if rid == 15227:
            rule_15227.append({"index": index, "addr": f"0x{addr:08x}", "ptr": f"0x{ptr:08x}", "count": count})
        for clause_index in range(count):
            clause = ptr + 16 * clause_index
            cond_addr, cond_count, mask_addr, mask_count, tag = struct.unpack("<IIIHH", read(image, clause, 16))
            if mask_count != len(VALUES):
                continue
            pairs = [struct.unpack("<HH", read(image, mask_addr + 4 * k, 4)) for k in range(mask_count)]
            if [a for a, _ in pairs] != VALUES:
                continue
            conditions = [struct.unpack("<HH", read(image, cond_addr + 4 * k, 4)) for k in range(cond_count)]
            matches.append({
                "rule_index": index,
                "rule_id": rid,
                "rule_addr": f"0x{addr:08x}",
                "clause_index": clause_index,
                "clause_addr": f"0x{clause:08x}",
                "conditions_addr": f"0x{cond_addr:08x}",
                "conditions": [list(x) for x in conditions],
                "mask_addr": f"0x{mask_addr:08x}",
                "mask_count": mask_count,
                "tag": tag,
                "focus_stacking": rid == 15227 and conditions and conditions[0] == (1320, 1)
                and all(pair == (0, 0) for pair in conditions[1:]),
                "first_pairs": [list(x) for x in pairs[:8]],
                "last_pairs": [list(x) for x in pairs[-4:]],
            })
    report = {"rules_addr": f"0x{RULES:08x}", "rules_count": NRULES,
              "matched_clause_count": len(matches), "rule_15227_rows": rule_15227,
              "matches": matches}
    text = json.dumps(report, indent=2) + "\n"
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    print(f"matched clauses: {len(matches)}")
    fs = [m for m in matches if m["focus_stacking"]]
    print(f"focus-stacking clauses: {len(fs)}")
    for m in matches:
        print(m["rule_id"], m["clause_addr"], "conds", m["conditions"],
              "mask", m["mask_addr"], "FOCUS" if m["focus_stacking"] else "")


if __name__ == "__main__":
    main()
