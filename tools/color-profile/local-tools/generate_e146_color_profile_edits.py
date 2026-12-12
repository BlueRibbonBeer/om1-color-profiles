#!/usr/bin/env python3
"""Generate E146 Color/Mono Profile data edits from an audited address map.

This is a clean-room, address-configured adaptation of the published E148
restoration recipe. It never writes firmware. It emits an edit plan consumed by
build_e14p_patch.py, and refuses incomplete maps or mismatched source bytes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

BASE = 0x60021020
PROFILE_MODES = [
    (54, (11, 0, 1, 0), "color-profile-1"),
    (55, (11, 0, 2, 0), "color-profile-2"),
    (56, (11, 0, 3, 0), "color-profile-3"),
    (57, (12, 0, 0, 1), "mono-profile-1"),
    (58, (12, 0, 0, 2), "mono-profile-2"),
    (59, (12, 0, 0, 3), "mono-profile-3"),
]


def number(v: int | str) -> int:
    return v if isinstance(v, int) else int(v, 0)


def hx(v: int) -> str:
    return f"0x{v:08x}"


class Image:
    def __init__(self, path: Path, want_sha: str):
        self.data = path.read_bytes()
        got = hashlib.sha256(self.data).hexdigest()
        if got != want_sha:
            raise ValueError(f"main sha256 {got}, expected {want_sha}")

    def read(self, addr: int, size: int) -> bytes:
        off = addr - BASE
        if off < 0 or off + size > len(self.data):
            raise ValueError(f"read {addr:#x}+{size} outside image")
        return self.data[off:off + size]


class Allocator:
    def __init__(self, regions: list[list[int]]):
        self.regions = [[(a + 3) & ~3, b] for a, b in regions]
        self.writes: dict[int, bytes] = {}

    def put(self, blob: bytes, why: str) -> int:
        for region in self.regions:
            addr, end = region
            if addr + len(blob) <= end:
                self.writes[addr] = blob
                region[0] = (addr + len(blob) + 3) & ~3
                return addr
        raise ValueError(f"no free region for {len(blob)} bytes: {why}")


def required(mapping: dict, path: str):
    cur = mapping
    for key in path.split("."):
        if key not in cur or cur[key] is None:
            raise ValueError(f"address map is incomplete: {path}")
        cur = cur[key]
    return cur


def emit(edits: dict[int, dict], addr: int, old: bytes, new: bytes, why: str) -> None:
    if len(old) != len(new):
        raise ValueError(f"{addr:#x}: size-changing edit")
    if addr in edits:
        raise ValueError(f"duplicate edit at {addr:#x}")
    edits[addr] = {"addr": hx(addr), "expect": old.hex(), "new": new.hex(), "why": why}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("main", type=Path)
    ap.add_argument("mapping", type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()

    cfg = json.loads(args.mapping.read_text(encoding="utf-8"))
    image = Image(args.main, cfg["input_main_sha256"])
    old_count = int(cfg["old_count"])
    stride = int(cfg["record_stride"])
    sentinel = int(cfg["sentinel_value"])
    desc = {int(k): number(v) for k, v in cfg["descriptor_records"].items()}
    old_records = number(cfg["old_records"])
    old_values = number(cfg["old_values"])
    free_regions = [[number(a), number(b)] for a, b in cfg["free_regions"]]
    allocator = Allocator(free_regions)
    edits: dict[int, dict] = {}

    # Validate descriptors and the three identical copies.
    desc_rows = {}
    for sid, addr in desc.items():
        rid, key, rp, vp, size, rec_stride = struct.unpack("<HHIIHH", image.read(addr, 16))
        if rid != sid or size != old_count * stride or rec_stride != stride:
            raise ValueError(f"descriptor {sid} mismatch at {addr:#x}: {(rid, key, rp, vp, size, rec_stride)}")
        desc_rows[sid] = (rp, vp)
    record_copies = [image.read(rp, old_count * stride) for rp, _ in desc_rows.values()]
    value_copies = [image.read(vp, old_count * 4) for _, vp in desc_rows.values()]
    if len(set(record_copies)) != 1 or len(set(value_copies)) != 1:
        raise ValueError("111/504/505 tables are not identical")
    if desc_rows[111] != (old_records, old_values):
        raise ValueError("map old_records/old_values differs from setting 111 descriptor")

    records = [image.read(old_records + stride * i, stride) for i in range(old_count)]
    values = list(struct.unpack(f"<{old_count}I", image.read(old_values, old_count * 4)))
    if values[-1] != sentinel or any(v in values for v, _, _ in PROFILE_MODES):
        raise ValueError(f"unexpected old value list: {values}")

    # Keep every stock index unchanged, including the stock sentinel at the
    # last old index. Append the six profiles, then copy the sentinel again so
    # an unmatched context-1 lookup still resolves to a sentinel, not MONO3.
    insert = old_count
    new_records = list(records)
    new_values = list(values)
    for value, words, _ in PROFILE_MODES:
        new_records.append(struct.pack("<4I", *words) + bytes(stride - 16))
        new_values.append(value)
    new_records.append(records[-1])
    new_values.append(values[-1])
    new_count = len(new_values)

    rec_addr = allocator.put(b"".join(new_records), "shared extended picture-mode records")
    val_addr = allocator.put(struct.pack(f"<{new_count}I", *new_values), "shared extended picture-mode values")
    for sid, addr in desc.items():
        old = image.read(addr + 4, 10)
        new = struct.pack("<IIH", rec_addr, val_addr, new_count * stride)
        emit(edits, addr + 4, old, new, f"setting {sid}: shared {new_count}-entry mode table")

    # Extend every rule clause whose pair list follows setting 111's value order.
    rules_addr = number(required(cfg, "rules.table"))
    rules_count = int(required(cfg, "rules.count"))
    focus_stacking_rule_id = int(required(cfg, "rules.focus_stacking_rule_id"))
    mask_cache: dict[bytes, int] = {}
    matched_clauses = 0
    for index in range(rules_count):
        row = image.read(rules_addr + 20 * index, 10)
        rid, _, ptr, clause_count = struct.unpack("<HHIH", row)
        for j in range(clause_count):
            clause = ptr + 16 * j
            cond_ptr, cond_count, mask_ptr, mask_count, _ = struct.unpack("<IIIHH", image.read(clause, 16))
            if mask_count != old_count:
                continue
            pairs = [struct.unpack("<HH", image.read(mask_ptr + 4 * k, 4)) for k in range(old_count)]
            if [p[0] for p in pairs] != values:
                continue
            matched_clauses += 1
            conditions = [struct.unpack("<HH", image.read(cond_ptr + 4 * k, 4)) for k in range(cond_count)]
            focus_stacking = (rid == focus_stacking_rule_id and conditions
                               and conditions[0] == (1320, 1)
                               and all(pair == (0, 0) for pair in conditions[1:]))
            mapped = dict(pairs)
            extra = []
            for value, _, kind in PROFILE_MODES:
                if focus_stacking:
                    extra.append((value, 1))              # Natural under Focus Stacking
                else:
                    ref = 3 if kind.startswith("mono") else 0  # Monotone / Vivid, as in the E148 recipe
                    extra.append((value, mapped[ref]))
            extended = pairs + extra + pairs[-1:]
            blob = b"".join(struct.pack("<HH", *p) for p in extended)
            if blob not in mask_cache:
                mask_cache[blob] = allocator.put(blob, f"extended rule mask for rule {rid}")
            emit(edits, clause + 8, image.read(clause + 8, 6), struct.pack("<IH", mask_cache[blob], new_count),
                 f"rule {rid}: extend picture-mode mask {old_count}->{new_count}")
    if matched_clauses == 0:
        raise ValueError("no picture-mode rule clauses matched setting 111 value order")

    # Add profile selectors to group 111 before its 3200 terminator.
    group_addr = number(cfg["group_111_record"])
    group_old = [int(v) for v in cfg["group_111_expected_children"]]
    group_new = [int(v) for v in cfg["group_111_new_children"]]
    old = image.read(group_addr + 2, 2 * len(group_new))
    old_prefix = list(struct.unpack(f"<{len(group_old)}H", old[:2 * len(group_old)]))
    if old_prefix != group_old or any(old[2 * len(group_old):]):
        raise ValueError(f"group-111 layout mismatch at {group_addr:#x}")
    emit(edits, group_addr + 2, old, struct.pack(f"<{len(group_new)}H", *group_new),
         "setting group 111: add Color/Mono profile selectors")

    # Carousel, labels and availability structures are address-configured.
    carousel = cfg["carousel"]
    carousel_table = number(required(cfg, "carousel.table"))
    carousel_count = int(required(cfg, "carousel.count"))
    carousel_ptr_sites = [number(v) for v in required(cfg, "carousel.pointer_sites")]
    carousel_count_sites = [number(v) for v in required(cfg, "carousel.count_sites")]
    carousel_insert = int(required(cfg, "carousel.insert_after")) + 1
    old_rows = [image.read(carousel_table + 20 * i, 20) for i in range(carousel_count)]
    profile_rows = []
    for value, _, kind in PROFILE_MODES:
        ids = required(cfg, f"carousel.profile_rows.{value}")
        profile_rows.append(struct.pack("<5I", *[number(v) for v in ids]))
    new_carousel = old_rows[:carousel_insert] + profile_rows + old_rows[carousel_insert:]
    car_addr = allocator.put(b"".join(new_carousel), "extended Picture Mode carousel")
    for site in carousel_ptr_sites:
        emit(edits, site, image.read(site, 4), struct.pack("<I", car_addr),
             "Picture Mode carousel pointer")
    for site in carousel_count_sites:
        emit(edits, site, image.read(site, 1), bytes([len(new_carousel)]),
             "Picture Mode carousel row count")

    labels = cfg["labels"]
    label_table = number(required(cfg, "labels.table"))
    label_count = int(required(cfg, "labels.count"))
    label_count_sites = [number(v) for v in required(cfg, "labels.count_sites")]
    label_ptr_sites = [number(v) for v in required(cfg, "labels.pointer_sites")]
    label_rows = [image.read(label_table + 8 * i, 8) for i in range(label_count)]
    for value, _, _ in PROFILE_MODES:
        label_id = number(required(cfg, f"labels.profile_ids.{value}"))
        label_rows.append(struct.pack("<II", value, label_id))
    lbl_addr = allocator.put(b"".join(label_rows), "extended value-to-label table")
    for site in label_count_sites:
        emit(edits, site, image.read(site, 1), bytes([len(label_rows)]),
             "value-to-label table count")
    for site in label_ptr_sites:
        emit(edits, site, image.read(site, 4), struct.pack("<I", lbl_addr),
             "value-to-label table pointer")

    availability = cfg["availability"]
    av_table = number(required(cfg, "availability.table"))
    av_count = int(required(cfg, "availability.count"))
    av_ptr_site = number(required(cfg, "availability.pointer_site"))
    av_count_site = number(required(cfg, "availability.count_site"))
    av_rows = [image.read(av_table + 8 * i, 8) for i in range(av_count)]
    for value, _, _ in PROFILE_MODES:
        av_id = number(required(cfg, f"availability.profile_ids.{value}"))
        av_rows.append(struct.pack("<IHH", value, av_id, 0))
    av_addr = allocator.put(b"".join(av_rows), "extended picture-mode availability table")
    emit(edits, av_ptr_site, image.read(av_ptr_site, 4), struct.pack("<I", av_addr),
         "availability table pointer")
    emit(edits, av_count_site, image.read(av_count_site, 1), bytes([len(av_rows)]),
         "availability table row count")

    # Materialize allocator writes as ordinary edits against erased/free bytes.
    for addr, blob in allocator.writes.items():
        emit(edits, addr, image.read(addr, len(blob)), blob, "allocated Color/Mono Profile table data")

    plan = {
        "image_base": hx(BASE),
        "input_main_sha256": cfg["input_main_sha256"],
        "metadata": {
            "old_count": old_count, "new_count": new_count,
            "record_table": hx(rec_addr), "value_table": hx(val_addr),
            "carousel_table": hx(car_addr), "label_table": hx(lbl_addr),
            "availability_table": hx(av_addr), "matched_rule_clauses": matched_clauses,
        },
        "edits": [edits[a] for a in sorted(edits)],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(plan["metadata"], indent=2))
    print(f"edits: {len(plan['edits'])}")


if __name__ == "__main__":
    main()
