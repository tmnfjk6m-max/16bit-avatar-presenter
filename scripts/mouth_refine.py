#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""局部精修：以人工先验为锚，在 ±8 格内找唇行（对比度法），避免全局误检。
用法: python mouth_refine.py <图> <cx> <cy> <hw> [--band 8]
"""
import sys
import numpy as np
from PIL import Image

SIZE = 160


def refine(path, cx0, cy0, hw0, band=8, half_x=18):
    im = Image.open(path).convert("RGB").resize((SIZE, SIZE), Image.NEAREST)
    hsv = np.asarray(im.convert("HSV")).astype(int)
    V, S = hsv[:, :, 2], hsv[:, :, 1]
    x0, x1 = max(cx0 - half_x, 2), min(cx0 + half_x, SIZE - 2)
    best = None
    for y in range(max(cy0 - band, 3), min(cy0 + band, SIZE - 3)):
        lipV, lipS = V[y, x0:x1].mean(), S[y, x0:x1].mean()
        upV, upS = V[y-3:y-1, x0:x1].mean(), S[y-3:y-1, x0:x1].mean()
        dnV = V[y+1:y+4, x0:x1].mean()
        score = (upV + dnV) / 2 - lipV + 0.8 * (lipS - upS)
        if best is None or score > best[0]:
            best = (score, y)
    score, cy = best
    # 唇宽：该行 ±2 行平均，S 高且 V 偏低段
    rowS = S[cy-2:cy+3, :].mean(0)
    rowV = V[cy-2:cy+3, :].mean(0)
    seg = (rowS > rowS.mean() + 0.4 * rowS.std()) & (rowV < rowV.mean() - 0.1 * rowV.std())
    seg[:x0] = False
    seg[x1:] = False
    idx = np.where(seg)[0]
    if len(idx) >= 4:
        cx = float(idx.mean()); lipw = int(idx.max() - idx.min() + 1)
    else:
        cx, lipw = cx0, int((hw0 - 6) * 2 + 1)
    hw = round((lipw - 1) / 2 + 6)
    print(f"{path}: cy {cy0}→{cy} (Δ{cy-cy0:+d}) cx {cx0}→{cx:.1f} 唇宽 {lipw} hw {hw0}→{hw} 分 {score:.1f}")
    return round(cx), cy, hw


if __name__ == "__main__":
    a = sys.argv[1:]
    refine(a[0], int(a[1]), int(a[2]), int(a[3]))
