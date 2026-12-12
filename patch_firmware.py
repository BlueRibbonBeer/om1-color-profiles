#!/usr/bin/env python3
"""One-command pure-Python patcher & repacker for CCWheel-5P / CCWheel-B.

Requires only Python 3.8+ standard library (Windows / macOS / Linux, zero WSL).
Strictly bound to the OM-1 II ported base (E146 -> E143 / E14P, Block 0 SHA-256
prefix 9c43cf0ff5ef7a97, 33,554,368 bytes).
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
EXPECTED_BODY_LEN = 33554368
EXPECTED_BASE_SHA_PREFIX = '9c43cf0ff5ef7a97'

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

    typ = container_bytes[0:2]
    if typ != b'OE':
        raise SystemExit(
            f'ERROR: {input_path} is not a valid OE firmware container (header={typ!r}).\n'
            f'错误：{input_path} 不是有效的 OE 相机固件容器。'
        )

    load_addr, body_len, ver, _, flags = struct.unpack_from('<IIHHH', container_bytes, 8)
    if body_len != EXPECTED_BODY_LEN or flags == 0 or (32 + body_len + 32) > len(container_bytes):
        raise SystemExit(
            f'ERROR: Unexpected Block 0 geometry (load=0x{load_addr:08x}, len={body_len}, '
            f'ver=0x{ver:04x}, flags=0x{flags:04x}).\n'
            f'Only OM-1 II ported base containers (33,554,368-byte Block 0) are supported.\n'
            f'错误：Block 0 结构不匹配，仅支持 OM-1 II 移植版基线固件容器。'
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
    if not base_sha.startswith(EXPECTED_BASE_SHA_PREFIX):
        raise SystemExit(
            'ERROR: Incompatible baseline firmware!\n'
            f'  Descrambled Block 0 SHA-256: {base_sha}\n'
            f'  Required SHA-256 prefix    : {EXPECTED_BASE_SHA_PREFIX}...\n'
            '  All hooks and table addresses are strictly bound to the OM-1 II ported base\n'
            '  (E146 -> E143 / E14P). Stock OM-1 (E143), stock OM-1 II (E146), and other\n'
            '  firmware versions are NOT compatible and are refused for safety.\n'
            '错误：基线固件不兼容！本套补丁中的所有 Hook 与表地址均严格绑定在 OM-1 II 移植版\n'
            '基线（E146 -> E143 / E14P，主块 SHA-256 前缀 9c43cf0ff5ef7a97）上；\n'
            '原厂 OM-1、原厂 OM-1 II 或其他版本无法直接套用，已拒绝继续以防变砖。'
        )

    print(f'[ok] Block 0 verified: load=0x{load_addr:08x} len={body_len} ver=0x{ver:04x} sha256={base_sha}')
    return dec_bytes


def run_patch(args):
    input_bin = os.path.abspath(args.input_bin)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)

    with open(input_bin, 'rb') as f:
        container_bytes = f.read()

    dec_bytes = descramble_and_verify_block0(container_bytes, input_bin)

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

    ref_sha = EXPECTED_OUT_SHA.get(variant)
    ref_status = 'UNKNOWN'
    if ref_sha:
        ref_status = 'EXACT MATCH' if out_sha == ref_sha else f'DIFFERS (expected {ref_sha})'

    print('')
    print(f'=== Summary ({variant}) ===')
    print(f'  Patched main block : {main_out}')
    print(f'  Flashable container: {bin_out}')
    print(f'  SD card image      : {card_out}')
    print(f'  Output SHA-256     : {out_sha} [{ref_status}]')
    print(f'  Block 0 tail cks   : 0x{cks:08x}')
    if ref_sha and out_sha != ref_sha:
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
