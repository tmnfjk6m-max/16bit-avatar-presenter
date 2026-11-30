#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""递归/多尺度寻唇：
1) 肤色找脸 → 切下半脸 ROI
2) ROI 内按尺度 0.5~1.5 滑窗，用「唇行对比度」响应（唇行 V 低于上下邻域、S 高于邻域）打分
3) 峰值窗口内定唇带 → cx / cy / 唇宽；并输出可视化
"""
import sys
import numpy as np
from PIL import Image, ImageDraw
from collections import deque

SIZE = 160


def skin_mask(hsv):
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    hue = (H < 32) | (H > 225)
    return hue & (S > 72) & (S < 215) & (V > 60)


def biggest(mask):
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    best = (0, None)
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not seen[y, x]:
                q = deque([(y, x)]); seen[y, x] = True; pts = []
                while q:
                    cy, cx = q.popleft(); pts.append((cy, cx))
                    for ny, nx in ((cy+1, cx), (cy-1, cx), (cy, cx+1), (cy, cx-1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True; q.append((ny, nx))
                if len(pts) > best[0]:
                    ys = [p[0] for p in pts]; xs = [p[1] for p in pts]
                    best = (len(pts), (min(xs), max(xs), min(ys), max(ys)))
    return best[1]


def lip_band(V, S, y0, y1, x0, x1):
    """在窗口内找唇行：V 相对上下邻域低、S 相对高。"""
    scores = []
    for y in range(y0 + 2, y1 - 1):
        lipV = V[y, x0:x1].mean()
        upV = V[max(y-3, y0):y-1, x0:x1].mean()
        dnV = V[y+1:min(y+4, y1), x0:x1].mean()
        lipS = S[y, x0:x1].mean()
        upS = S[max(y-3, y0):y-1, x0:x1].mean()
        dark = (upV + dnV) / 2 - lipV          # 比上下暗多少
        sat = lipS - upS                        # 比上方更红
        scores.append((dark * 1.0 + sat * 0.8, y, dark, sat))
    if not scores:
        return None
    s, y, dark, sat = max(scores)
    return s, y, dark, sat


def run(path, out_png):
    im = Image.open(path).convert("RGB").resize((SIZE, SIZE), Image.NEAREST)
    hsv = np.asarray(im.convert("HSV")).astype(int)
    V, S = hsv[:, :, 2], hsv[:, :, 1]
    fb = biggest(skin_mask(hsv))
    x0, x1, y0, y1 = fb
    fw, fh = x1 - x0 + 1, y1 - y0 + 1
    # 1) 下半脸
    lo_y = y0 + int(fh * 0.42)
    best = None
    # 2) 多尺度滑窗（相对下半脸高度 0.5~1.5）
    for s in (0.5, 0.75, 1.0, 1.25, 1.5):
        wh = int(fh * 0.55 * s)
        for ty in range(lo_y, min(y1 - 6, lo_y + int(fh * 0.55))):
            wy0, wy1 = ty, min(ty + wh, y1)
            if wy1 - wy0 < 12:
                continue
            r = lip_band(V, S, wy0, wy1, x0 + int(fw*0.2), x1 - int(fw*0.2))
            if r is None:
                continue
            score, cy, dark, sat = r
            if best is None or score > best[0]:
                best = (score, cy, dark, sat, s, (wy0, wy1))
    if best is None:
        print(path, "fail"); return None
    score, cy, dark, sat, scale, win = best
    # 3) 唇宽：该行及上下各 2 行内，S 高于局部中位且 V 偏低的连续段
    row = S[max(cy-2, 0):cy+3, x0:x1].mean(0)
    rowV = V[max(cy-2, 0):cy+3, x0:x1].mean(0)
    thr_s = row.mean() + 0.35 * row.std()
    thr_v = rowV.mean() - 0.15 * rowV.std()
    idx = np.where((row > thr_s) & (rowV < thr_v))[0]
    if len(idx) >= 4:
        cx = x0 + float(idx.mean())
        lipw = int(idx.max() - idx.min() + 1)
    else:
        cx, lipw = (x0 + x1) / 2, int(fw * 0.36)
    hw = round((lipw - 1) / 2 + 6)
    print(f"{path}")
    print(f"  脸框 x[{x0},{x1}] y[{y0},{y1}] 脸宽 {fw} 脸高 {fh}")
    print(f"  最佳尺度 {scale} 窗口 {win} 唇行 cy={cy} 暗差 {dark:.1f} 饱和差 {sat:.1f}")
    print(f"  唇宽 {lipw} → --cx {round(cx)} --cy {cy} --hw {hw}")
    im2 = im.resize((480, 480), Image.NEAREST)
    d = ImageDraw.Draw(im2)
    k = 3
    d.rectangle([x0*k, y0*k, x1*k, y1*k], outline=(0, 200, 255), width=1)
    d.rectangle([x0*k, win[0]*k, x1*k, win[1]*k], outline=(0, 255, 0), width=1)
    d.rectangle([(cx-lipw/2)*k, (cy-3)*k, (cx+lipw/2)*k, (cy+3)*k], outline=(255, 0, 0), width=2)
    im2.save(out_png)
    return round(cx), cy, hw


if __name__ == "__main__":
    for p in sys.argv[1:]:
        run(p, p.replace(".png", "_rec.png"))
