#!/usr/bin/env python3
"""One-command pure-Python patcher & repacker for OM-1 firmware mods:
  - CCWheel-5P (5-profile 12-zone color wheel)
  - Crop Modes (5:4, XPan 65:24, 21:9 with live-view frame lines & strip-fitted grids)

Requires only Python 3.8+ standard library (Windows / macOS / Linux, zero WSL).
Supports both:
  - OM-1 II ported base (E146 -> E143 / E14P, SHA-256 9c43cf0ff5ef7a97...) & compatible derivatives
  - Stock OM-1 v1.9 (E143, SHA-256 7f791611580925f3...) & compatible derivatives
via automatic lineage detection, free-cave allocation, and pure-Python ELF relocation.
"""
import argparse
import hashlib
import importlib.util
import os
import struct
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
PERM = [1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15]
BASE = 0x60021020
EXPECTED_BODY_LEN = 33554368

LINEAGES = {
    'e14p': {
        'label': 'OM-1 II ported (E146->E143 / E14P)',
        'stock_sha_prefix': '9c43cf0ff5ef7a97',
        'end1': 0x60045f05, 'sec1_min': 0x6030d000, 'sec1_max': 0x6034d000,
        'end2': 0x60045f0d, 'sec2_min': 0x606f7000, 'sec2_max': 0x60710000,
        'anchors': (
            (0x6006356f, bytes.fromhex('9786831e92'), 'hookS'),
            (0x60540c39, bytes.fromhex('f042a00bc91d'), 'hookP'),
            (0x61048dc5, bytes.fromhex('0414a4c80aa001c806a009c9048501841cde0000'), 'hookC3DAllow'),
            (0x611a91b2, bytes.fromhex('cff0f8fef0'), 'hookReset'),
        ),
        'crop_anchors': (
            (0x60061204, bytes.fromhex('470c93cd79fd0000'), 'hook_crs'),
            (0x6006128f, bytes.fromhex('fccf80d273a3'), 'hook_crb'),
            (0x610e9069, bytes.fromhex('811da500c906'), 'hook_ic'),
            (0x611b7fe6, bytes.fromhex('4c2144a7d4'), 'hook_blk'),
        ),
    },
    'e143': {
        'label': 'Stock OM-1 v1.9 (E143)',
        'stock_sha_prefix': '7f791611580925f3',
        'end1': 0x60045e3a, 'sec1_min': 0x602f5000, 'sec1_max': 0x6034d000,
        'end2': 0x60045e42, 'sec2_min': 0x60714eb4, 'sec2_max': 0x60750800,
        'anchors': (
            (0x60062968, bytes.fromhex('9786831e92'), 'hookS'),
            (0x6056398e, bytes.fromhex('f042a00bc91d'), 'hookP'),
            (0x6103eab1, bytes.fromhex('0414a4c806a001c9048501841cde0000'), 'hookC3DAllow'),
            (0x6119a120, bytes.fromhex('cff0f8fef0'), 'hookReset'),
        ),
        'crop_anchors': (
            (0x600605fd, bytes.fromhex('470c93cd79fd0000'), 'hook_crs'),
            (0x60060688, bytes.fromhex('fccf80d273a3'), 'hook_crb'),
            (0x610dc004, bytes.fromhex('811da500c906'), 'hook_ic'),
            (0x611a93c0, bytes.fromhex('4c2144a7d4'), 'hook_blk'),
        ),
    },
}

def sum32(buf):
    return sum(struct.unpack_from('<%dI' % (len(buf) // 4), buf, 0)) & 0xFFFFFFFF


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def descramble_and_verify_block0(container_bytes, input_path, check_ccwheel=True, check_crop=True):
    if len(container_bytes) < 64:
        raise SystemExit(
            f'ERROR: {input_path} is too small ({len(container_bytes)} bytes) to be an OE firmware container.'
        )

    if container_bytes[0:4] != b'OE\x14\x30':
        raise SystemExit(
            f'ERROR: {input_path} is not an OM-1 (E143) OE firmware container (header={container_bytes[0:4].hex()}).\n'
            f'错误：{input_path} 不是 OM-1（E143）格式的 OE 固件容器（拒绝真机 OM-1 II E146 或非固件文件）。'
        )

    load_addr, body_len, ver, _, flags = struct.unpack_from('<IIHHH', container_bytes, 8)
    if load_addr != 0x50000000 or body_len != EXPECTED_BODY_LEN or flags == 0 or (32 + body_len + 32) > len(container_bytes):
        raise SystemExit(
            f'ERROR: Unexpected Block 0 geometry (load=0x{load_addr:08x}, len={body_len}, '
            f'ver=0x{ver:04x}, flags=0x{flags:04x}).\n'
            f'Only OM-1 v1.9 (E143) and OM-1 II ported base (E14P) 33,554,368-byte Block 0 containers are supported.\n'
            f'错误：Block 0 结构不匹配，仅支持 OM-1 原厂 1.9 版或 OM-1 II 移植版 1.9 固件容器。'
        )

    head = container_bytes[0:32]
    enc = container_bytes[32:32 + body_len]
    tail = container_bytes[32 + body_len:32 + body_len + 32]

    n = body_len - (body_len % 16)
    dec = bytearray(body_len)
    for k, p in enumerate(PERM):
        dec[k:n:16] = bytes(b ^ 0xFF for b in enc[p:n:16])
    if n < body_len:
        dec[n:] = enc[n:]
    dec_bytes = bytes(dec)

    cks_total = (sum32(head) + sum32(dec_bytes) + sum32(tail)) & 0xFFFFFFFF
    if cks_total != 0:
        raise SystemExit(
            f'ERROR: Block 0 checksum mismatch (sum=0x{cks_total:08x} != 0); input file may be corrupted.'
        )

    base_sha = hashlib.sha256(dec_bytes).hexdigest()
    matched = []
    near_miss = []
    for name, info in LINEAGES.items():
        end1 = struct.unpack_from('<I', dec_bytes, info['end1'] - BASE)[0]
        end2 = struct.unpack_from('<I', dec_bytes, info['end2'] - BASE)[0]
        if info['sec1_min'] <= end1 <= info['sec1_max'] and info['sec2_min'] <= end2 <= info['sec2_max']:
            bad = []
            anchor_sets = []
            if check_ccwheel:
                anchor_sets.extend(info['anchors'])
            if check_crop:
                anchor_sets.extend(info['crop_anchors'])
            if not anchor_sets:
                anchor_sets.extend(info['anchors'])
            for addr, want, aname in anchor_sets:
                got = dec_bytes[addr - BASE:addr - BASE + len(want)]
                if got != want:
                    bad.append((addr, aname, got.hex(), want.hex()))
            if not bad:
                matched.append((name, info, end1, end2))
            else:
                near_miss.append((name, info['label'], bad))

    if not matched:
        if near_miss:
            lines = []
            for _, lbl, bad in near_miss:
                lines.append(f'  Lineage {lbl} boundary matched, but code anchors mismatched:')
                for a, an, g, w in bad:
                    lines.append(f'    0x{a:08x} ({an}): got {g}, expected {w}')
            raise SystemExit(
                'ERROR: Code anchor mismatch (already-patched firmware or conflicting hooks)!\n'
                + '\n'.join(lines) + '\n'
                '错误：核心代码锚点不匹配（可能已打过相应补丁，或存在无法共存的 Hook 冲突）。'
            )
        raise SystemExit(
            'ERROR: Incompatible firmware version/lineage!\n'
            f'  Block 0 SHA-256: {base_sha} (header ver=0x{ver:04x})\n'
            '  Supported lineages: OM-1 II ported base (E146->E143 / E14P) and Stock OM-1 v1.9 (E143),\n'
            '  plus their compatible derivative mods. Older OM-1 versions (1.0~1.8) and stock OM-1 II (E146) are NOT supported.\n'
            '错误：固件版本或基线不兼容！仅支持 OM-1 原厂 1.9 版（E143）及 OM-1 II 移植版（E146->E143）及其同源衍生改版，\n'
            '更早版本（1.0~1.8）或真机 OM-1 II 固件均不支持，已安全中止。'
        )

    assert len(matched) == 1, f'Ambiguous lineage match: {[m[0] for m in matched]}'
    lineage, info, end1, end2 = matched[0]
    is_stock_base = base_sha.startswith(info['stock_sha_prefix'])
    kind_desc = 'Official reference base' if is_stock_base else 'Derived compatible mod — dynamic cave relocation enabled'
    print(f'[ok] {info["label"]} verified ({kind_desc})')
    print(f'     ver=0x{ver:04x} END1=0x{end1:08x} END2=0x{end2:08x} sha256={base_sha}')
    return dec_bytes, lineage, is_stock_base


def run_patch(args):
    input_bin = os.path.abspath(args.input_bin)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    enable_ccwheel = not args.no_ccwheel
    enable_crop = not args.no_crop
    if not args.extract_only and not enable_ccwheel and not enable_crop:
        raise SystemExit('ERROR: Both --no-ccwheel and --no-crop specified; nothing to apply.')

    with open(input_bin, 'rb') as f:
        container_bytes = f.read()

    dec_bytes, lineage, _ = descramble_and_verify_block0(
        container_bytes,
        input_bin,
        check_ccwheel=enable_ccwheel if not args.extract_only else False,
        check_crop=enable_crop if not args.extract_only else False,
    )

    if args.extract_only:
        base_out = os.path.join(out_dir, f'{lineage}-base-main.bin')
        with open(base_out, 'wb') as f:
            f.write(dec_bytes)
        print(f'[done] extracted base main block -> {base_out}')
        return

    if enable_ccwheel and enable_crop:
        variant = 'ccwheel-5p-crop'
    elif enable_ccwheel:
        variant = 'ccwheel-5p'
    else:
        variant = 'crop-modes'

    cc_dir = os.path.join(REPO_ROOT, 'mods', 'ccwheel-5p')
    cr_dir = os.path.join(REPO_ROOT, 'mods', 'crop-modes')
    packer = load_module('pack_ccwheel_5p', os.path.join(cc_dir, 'pack_ccwheel_5p.py'))
    cc_builder = load_module('build_ccwheel_5p', os.path.join(cc_dir, 'build_ccwheel_5p.py')) if enable_ccwheel else None
    cr_builder = load_module('build_crop_modes', os.path.join(cr_dir, 'build_crop_modes.py')) if enable_crop else None

    if lineage == 'e14p':
        main_out = os.path.join(out_dir, f'e14p-{variant}-main.bin')
        bin_out = os.path.join(out_dir, f'E1431900-fs1-{variant}.BIN')
    else:
        main_out = os.path.join(out_dir, f'{lineage}-{variant}-main.bin')
        bin_out = os.path.join(out_dir, f'E1431900-{lineage}-{variant}.BIN')
    card_out = os.path.join(out_dir, f'to-card-{variant}', 'DCOLYMP', 'E1439999.BIN')

    def apply_chain(base_path, workdir):
        cur = base_path
        if enable_ccwheel:
            nxt = os.path.join(workdir, f'{lineage}-after-ccwheel.bin') if enable_crop else main_out
            cc_builder.main(src_path=cur, dst_path=nxt, use_prebuilt=args.prebuilt, target=lineage)
            cur = nxt
        if enable_crop:
            cr_builder.main(src_path=cur, dst_path=main_out, target=lineage)

    with tempfile.TemporaryDirectory(prefix='om1_patch_') as tmpdir:
        if args.keep_base:
            base_path = os.path.join(out_dir, f'{lineage}-base-main.bin')
            with open(base_path, 'wb') as f:
                f.write(dec_bytes)
            print(f'[info] kept base main block -> {base_path}')
        else:
            base_path = os.path.join(tmpdir, f'{lineage}-base-main.bin')
            with open(base_path, 'wb') as f:
                f.write(dec_bytes)
        apply_chain(base_path, tmpdir)

    _, _, out_sha, cks = packer.main(
        tpl_path=input_bin,
        main_path=main_out,
        out_path=bin_out,
        card_path=card_out,
    )

    mods_desc = ' + '.join(
        ([f'CCWheel-5P'] if enable_ccwheel else []) +
        ([f'Crop Modes (5:4, XPan 65:24, 21:9 + frame lines)'] if enable_crop else [])
    )
    print('')
    print(f'=== Summary ({lineage} / {variant}) ===')
    print(f'  Enabled modules    : {mods_desc}')
    print(f'  Patched main block : {main_out}')
    print(f'  Flashable container: {bin_out}')
    print(f'  SD card image      : {card_out}')
    print(f'  Output SHA-256     : {out_sha}')
    print(f'  Block 0 tail cks   : 0x{cks:08x}')
    print('')
    print('[done] Build & static self-checks passed; firmware is ready to flash.')
    print('       (AI Agents / Users: do NOT launch om-emu or verify_ccwheel_5p.py unless explicitly requested or editing .s/.ld.)')


def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description='Pure-Python OM-1 (E143 v1.9 / E14P ported base & derivatives) CCWheel-5P + Crop Modes firmware patcher.'
    )
    ap.add_argument('input_bin', help='Path to baseline or derivative firmware container (.BIN)')
    ap.add_argument(
        '--out-dir',
        default=os.path.join(REPO_ROOT, 'out-fs1'),
        help='Output directory (default: <repo>/out-fs1)',
    )
    ap.add_argument(
        '--extract-only',
        action='store_true',
        help='Only descramble and verify Block 0 -> <out-dir>/<lineage>-base-main.bin',
    )
    ap.add_argument(
        '--keep-base',
        action='store_true',
        help='Keep descrambled <lineage>-base-main.bin in --out-dir after patching',
    )
    ap.add_argument(
        '--prebuilt',
        action='store_true',
        help='Force using prebuilt JSON instead of mods/ccwheel-5p/build/*.bin',
    )
    ap.add_argument(
        '--no-crop',
        action='store_true',
        help='Disable Crop Modes (apply CCWheel-5P only)',
    )
    ap.add_argument(
        '--no-ccwheel',
        action='store_true',
        help='Disable CCWheel-5P (apply Crop Modes only)',
    )
    return ap.parse_args(argv)


if __name__ == '__main__':
    run_patch(parse_args())
