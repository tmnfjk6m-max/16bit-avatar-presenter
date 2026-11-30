#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 AI 头像压成 16-bit 像素头像（160 网格、96 色、最近邻放大），并出叠线检查图。"""
import sys
from PIL import Image, ImageDraw

SIZE = 160
COLORS = 96
SCALE = 4  # 检查图放大倍数


def pixelize(src, dst):
    im = Image.open(src).convert("RGB")
    w, h = im.size
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w + s) // 2, (h + s) // 2))
    small = im.resize((SIZE, SIZE), Image.LANCZOS)
    q = small.quantize(colors=COLORS, method=Image.MEDIANCUT, dither=Image.NONE).convert("RGB")
    q.resize((SIZE * 4, SIZE * 4), Image.NEAREST).save(dst)
    return q


def grid(q, dst):
    big = q.resize((SIZE * SCALE, SIZE * SCALE), Image.NEAREST)
    d = ImageDraw.Draw(big)
    for i in range(0, SIZE + 1, 10):
        d.line([(i * SCALE, 0), (i * SCALE, SIZE * SCALE)], fill=(0, 200, 0), width=1)
        d.line([(0, i * SCALE), (SIZE * SCALE, i * SCALE)], fill=(0, 200, 0), width=1)
    big.save(dst)


for name in sys.argv[1:]:
    q = pixelize(f"{name}_raw.png", f"{name}16.png")
    grid(q, f"{name}_grid.png")
    print("done", name)
