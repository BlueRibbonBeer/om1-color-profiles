#!/usr/bin/env python3
"""Pre-render 5:4, XPan, and 21:9 OSD type-11 icon streams into crop_icons.json.

Only needed if regenerating crop_icons.json (requires Pillow + numpy).
Runtime patching in build_crop_modes.py / patch_firmware.py reads crop_icons.json
using Python stdlib only.
"""
import json
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

CROP_LABELS = ('5:4', 'XPan', '21:9')


def encode11(px, w, h):
    """OSD type-11 RLE stream; no run crosses a row's end."""
    toks, i = [], 0
    while i < len(px):
        v, r = int(px[i]), 1
        while r < 16 and (i + r) % w and int(px[i + r]) == v:
            r += 1
        toks.append((v << 4) | (r - 1))
        i += r
    out = bytearray([
        (h - 1) & 255,
        (((h - 1) >> 8) & 3) | (((w - 1) & 15) << 4),
        ((w - 1) >> 4) & 63,
        11,
    ])
    for k in range(0, len(toks), 5):
        word_ = 0
        for s, t in enumerate(toks[k:k + 5]):
            word_ |= t << (12 * s)
        out += word_.to_bytes(8, 'little')
    return bytes(out)


def _find_font(size):
    candidates = [
        '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf',
        r'C:\Windows\Fonts\arialbd.ttf',
        r'C:\Windows\Fonts\segoeuib.ttf',
        r'C:\Windows\Fonts\calibrib.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def render_word(txt, cap_h, max_w, sx=0.88):
    font = _find_font(120)
    tmp = Image.new('L', (900, 240), 0)
    draw = ImageDraw.Draw(tmp)
    draw.text((20, 20), txt, fill=255, font=font)
    arr = np.array(tmp)
    ys, xs = np.where(arr > 0)
    crop = arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    scale = cap_h / crop.shape[0]
    w = crop.shape[1] * scale * sx
    sq = min(1.0, max_w / w)
    out_w = max(1, round(w * sq))
    out_h = max(1, round(crop.shape[0] * scale))
    small = np.array(Image.fromarray(crop).resize((out_w, out_h), Image.Resampling.BOX), dtype=float) / 255.0
    return small


def quant_outlined(cov, th=(0.30, 0.50, 0.70)):
    px = np.zeros(cov.shape, dtype=np.uint8)
    px[cov >= th[0]] = 12
    px[cov >= th[1]] = 11
    px[cov >= th[2]] = 10
    ink = (px > 0).astype(np.uint8) * 255
    dil = Image.fromarray(ink).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MaxFilter(3))
    border = (np.array(dil) > 0) & (px == 0)
    px[border] = 7
    return px


def make_outlined(txt, w, h, cap, base):
    small = render_word(txt, cap, w - 6)
    cov = np.zeros((h, w), dtype=float)
    y0 = max(0, base - small.shape[0])
    x0 = max(0, (w - small.shape[1]) // 2)
    sh = cov[y0:y0 + small.shape[0], x0:x0 + small.shape[1]]
    cov[y0:y0 + sh.shape[0], x0:x0 + sh.shape[1]] = small[:sh.shape[0], :sh.shape[1]]
    return quant_outlined(cov)


def make_cell(txt, w=160, h=48, cap=32, base=39):
    small = render_word(txt, cap, w - 20)
    cov = np.zeros((h, w), dtype=float)
    y0 = max(0, base - small.shape[0])
    x0 = max(0, (w - small.shape[1]) // 2)
    sh = cov[y0:y0 + small.shape[0], x0:x0 + small.shape[1]]
    cov[y0:y0 + sh.shape[0], x0:x0 + sh.shape[1]] = small[:sh.shape[0], :sh.shape[1]]
    px = np.zeros(cov.shape, dtype=np.uint8)
    px[cov >= 0.15] = 15
    px[cov >= 0.40] = 14
    px[cov >= 0.66] = 13
    return px


def main():
    streams = []
    for t in CROP_LABELS:
        px = make_outlined(t, 100, 76, 31, 53)
        streams.append({'w': 100, 'h': 76, 'label': f'scp_strip_{t}', 'hex': encode11(px.flatten(), 100, 76).hex()})
    for t in CROP_LABELS:
        px = make_outlined(t, 46, 34, 24, 28)
        streams.append({'w': 46, 'h': 34, 'label': f'topbar_{t}', 'hex': encode11(px.flatten(), 46, 34).hex()})
    for t in CROP_LABELS:
        px = make_cell(t, 160, 48, 32, 39)
        streams.append({'w': 160, 'h': 48, 'label': f'scp_cell_{t}', 'hex': encode11(px.flatten(), 160, 48).hex()})

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crop_icons.json')
    with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(streams, f, indent=2)
        f.write('\n')
    print(f'Wrote {len(streams)} icon streams to {out_path} (total {sum(len(s["hex"])//2 for s in streams)} bytes)')


if __name__ == '__main__':
    main()
