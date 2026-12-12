#!/usr/bin/env python3
"""One-command pure-Python patcher & repacker for CCWheel-5P / CCWheel-B.

Requires only Python 3.8+ standard library (Windows / macOS / Linux, zero WSL).
Supports the OM-1 II ported base (E146 -> E143 / E14P, SHA-256 9c43cf0ff5ef7a97...)
and any compatible E14P-lineage derivative firmware (e.g. modded E1439999.BIN)
via automatic free-cave allocation and pure-Python ELF relocation.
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
EXPECTED_BASE_SHA_PREFIX = '9c43cf0ff5ef7a97'
SEC1_MIN, SEC1_MAX = 0x6030d000, 0x6034d000
SEC2_MIN, SEC2_MAX = 0x606f7000, 0x60710000
LINEAGE_ANCHORS = (
    (0x6006356f, bytes.fromhex('9786831e92'), 'hookS'),
    (0x60540c39, bytes.fromhex('f042a00bc91d'), 'hookP'),
    (0x61048dc5, bytes.fromhex('0414a4c80aa001c806a009c9048501841cde0000'), 'hookC3DAllow'),
    (0x611a91b2, bytes.fromhex('cff0f8fef0'), 'hookReset'),
)

EXPECTED_OUT_SHA = {
    'ccwheel-5p': 'd6f1c33ca1c5c192553d42f0d89985389802c60cb01a7fde4628753e1a721e58',
    'ccwheel-b':  '6204ef3070056bb42a521f78ccdd4d3f96a44eff7b4e907e1191f88a30267b12',
}


def sum32(buf):
    return sum(struct.unpack_from('<%dI' % (len(buf) // 4), buf, 0)) & 0xFFFFFFFF


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def descramble_and_verify_block0(container_bytes, input_path):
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
            f'Only OM-1 II ported base containers (33,554,368-byte Block 0) are supported.\n'
            f'错误：Block 0 结构不匹配，仅支持基于 OM-1 II 移植版的 OM-1 固件容器。'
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
    end1 = struct.unpack_from('<I', dec_bytes, 0x60045f05 - BASE)[0]
    end2 = struct.unpack_from('<I', dec_bytes, 0x60045f0d - BASE)[0]
    if not (SEC1_MIN <= end1 <= SEC1_MAX and SEC2_MIN <= end2 <= SEC2_MAX):
        raise SystemExit(
            'ERROR: Incompatible firmware lineage (not an OM-1 II ported E146->E143 / E14P image)!\n'
            f'  Block 0 SHA-256 : {base_sha}\n'
            f'  Section ends    : END1=0x{end1:08x}, END2=0x{end2:08x}\n'
            '  Stock OM-1 (E143), stock OM-1 II (E146), and other models are NOT supported.\n'
            '错误：固件基线不兼容！该镜像不是基于 OM-1 II 移植版（E146 -> E143 / E14P）的 OM-1 固件\n'
            '（原厂 OM-1、原厂 OM-1 II 或其他版本均不支持，已中止以防变砖）。'
        )

    bad_anchors = []
    for addr, want, name in LINEAGE_ANCHORS:
        got = dec_bytes[addr - BASE:addr - BASE + len(want)]
        if got != want:
            bad_anchors.append((addr, name, got.hex(), want.hex()))
    if bad_anchors:
        details = '\n'.join(
            f'  0x{a:08x} ({n}): got {g}, expected {w}' for a, n, g, w in bad_anchors
        )
        raise SystemExit(
            'ERROR: E14P code anchor mismatch (incompatible version or already-patched / conflicting mod)!\n'
            f'{details}\n'
            '错误：关键代码锚点不匹配（可能为不兼容版本、已打过色轮补丁、或存在 Hook 冲突）。'
        )

    is_stock_base = base_sha.startswith(EXPECTED_BASE_SHA_PREFIX)
    if is_stock_base:
        print(f'[ok] Official OM-1 II ported base verified (load=0x{load_addr:08x} ver=0x{ver:04x} sha256={base_sha})')
    else:
        print(
            f'[ok] Derived OM-1 II ported base verified (E146->E143 lineage, sha256={base_sha}, '
            f'END1=0x{end1:08x}, END2=0x{end2:08x}) — dynamic cave relocation enabled'
        )
    return dec_bytes, is_stock_base


def run_patch(args):
    input_bin = os.path.abspath(args.input_bin)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    with open(input_bin, 'rb') as f:
        container_bytes = f.read()

    dec_bytes, is_stock_base = descramble_and_verify_block0(container_bytes, input_bin)

    if args.extract_only:
        base_out = os.path.join(out_dir, 'e14p-base-main.bin')
        with open(base_out, 'wb') as f:
            f.write(dec_bytes)
        print(f'[done] extracted base main block -> {base_out}')
        return

    variant = args.variant
    variant_us = variant.replace('-', '_')
    vdir = os.path.join(REPO_ROOT, 'stage3-tools', variant)
    builder = load_module(f'build_{variant_us}', os.path.join(vdir, f'build_{variant_us}.py'))
    packer = load_module(f'pack_{variant_us}', os.path.join(vdir, f'pack_{variant_us}.py'))

    main_out = os.path.join(out_dir, f'e14p-{variant}-main.bin')
    bin_out = os.path.join(out_dir, f'E1431900-fs1-{variant}.BIN')
    card_out = os.path.join(out_dir, f'to-card-{variant}', 'DCOLYMP', 'E1439999.BIN')

    if args.keep_base:
        base_path = os.path.join(out_dir, 'e14p-base-main.bin')
        with open(base_path, 'wb') as f:
            f.write(dec_bytes)
        print(f'[info] kept base main block -> {base_path}')
        builder.main(src_path=base_path, dst_path=main_out, use_prebuilt=args.prebuilt)
    else:
        with tempfile.TemporaryDirectory(prefix='om1_patch_') as tmpdir:
            base_path = os.path.join(tmpdir, 'e14p-base-main.bin')
            with open(base_path, 'wb') as f:
                f.write(dec_bytes)
            builder.main(src_path=base_path, dst_path=main_out, use_prebuilt=args.prebuilt)

    _, _, out_sha, cks = packer.main(
        tpl_path=input_bin,
        main_path=main_out,
        out_path=bin_out,
        card_path=card_out,
    )

    ref_sha = EXPECTED_OUT_SHA.get(variant) if is_stock_base else None
    if is_stock_base and ref_sha:
        ref_status = 'EXACT MATCH' if out_sha == ref_sha else f'DIFFERS (expected {ref_sha})'
    else:
        ref_status = 'DERIVED BASE — verified self-consistent'

    print('')
    print(f'=== Summary ({variant}) ===')
    print(f'  Patched main block : {main_out}')
    print(f'  Flashable container: {bin_out}')
    print(f'  SD card image      : {card_out}')
    print(f'  Output SHA-256     : {out_sha} [{ref_status}]')
    print(f'  Block 0 tail cks   : 0x{cks:08x}')
    if is_stock_base and ref_sha and out_sha != ref_sha:
        print('  NOTE: SHA-256 differs from reference (expected only if you edited/rebuilt .s/.ld or patches).')


def parse_args(argv=None):
    ap = argparse.ArgumentParser(
        description='Pure-Python OM-1 (OM-1 II port base) CCWheel-5P / CCWheel-B firmware patcher.'
    )
    ap.add_argument('input_bin', help='Path to baseline firmware container (OM1-2-PORT-VERSION.BIN)')
    ap.add_argument(
        '--variant',
        choices=('ccwheel-5p', 'ccwheel-b'),
        default='ccwheel-5p',
        help='Firmware mod variant to build (default: ccwheel-5p)',
    )
    ap.add_argument(
        '--out-dir',
        default=os.path.join(REPO_ROOT, 'out-fs1'),
        help='Output directory (default: <repo>/out-fs1)',
    )
    ap.add_argument(
        '--extract-only',
        action='store_true',
        help='Only descramble and verify Block 0 -> <out-dir>/e14p-base-main.bin',
    )
    ap.add_argument(
        '--keep-base',
        action='store_true',
        help='Keep descrambled e14p-base-main.bin in --out-dir after patching',
    )
    ap.add_argument(
        '--prebuilt',
        action='store_true',
        help='Force using prebuilt.json instead of stage3-tools/<variant>/build/*.bin',
    )
    return ap.parse_args(argv)


if __name__ == '__main__':
    run_patch(parse_args())
