#!/usr/bin/env python3
"""8-bit 像素头像说话器（程序绘嘴，零 AI 伪影）。

用法：
  python3 pixel_talk.py --face 头像.png --audio 旁白.wav --out 成片.mp4 \
      [--fps 12] [--size 112] [--cx 56 --cy 64 --hw 8] [--colors 24]

做法：把头像压到 112×112（最近邻），按音量四档就地重绘嘴部十余像素，
不贴图、不重绘别处，故无接缝、无糊块。
"""
import argparse, math, os, subprocess, tempfile, wave
import numpy as np
from PIL import Image


def read_wav(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit("需 16-bit PCM wav")
        sr, n, raw = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if n > 1:
        data = data.reshape(-1, n).mean(axis=1)
    return data / 32768.0, sr


def envelope(samples, sr, fps):
    hop = max(1, int(round(sr / fps)))
    return np.array([float(np.sqrt(np.mean(samples[i:i + hop] ** 2)))
                     for i in range(0, max(1, len(samples) - hop + 1), hop)])


def levels(env, t1=0.10, t2=0.34, t3=0.62):
    ref = max(np.percentile(env, 92), 1e-6)
    rel = env / ref
    lv = np.where(rel < t1, 0, np.where(rel < t2, 1, np.where(rel < t3, 2, 3))).astype(int)
    for i in range(1, len(lv) - 1):
        if lv[i - 1] == lv[i + 1] != lv[i]:
            lv[i] = lv[i - 1]
    return lv


def paint_mouth(img, level, cx, cy, hw, style=8):
    """就地重绘嘴部：0 闭 / 1 缝 / 2 微开 / 3 大开。style 8 或 16。"""
    if level == 0:
        return img
    out = img.copy()
    px = out.load()

    def row(y, half, col, inset=0):
        for x in range(cx - half + inset, cx + half - inset + 1):
            if 0 <= y < out.height and 0 <= x < out.width:
                px[x, y] = col

    if style == 16:
        cav = (78, 30, 34)
        lipd = (48, 20, 18)
        tooth = (230, 212, 180)
        tongue = (120, 48, 48)
        lipb = (200, 150, 120)
        if level == 1:
            row(cy, hw - 5, lipd)
        elif level == 2:
            row(cy - 1, hw - 7, tooth)
            row(cy, hw - 4, cav)
            row(cy + 1, hw - 6, cav)
            row(cy + 2, hw - 7, lipb)
        else:
            row(cy - 2, hw - 8, lipd)
            row(cy - 1, hw - 6, tooth)
            row(cy, hw - 3, cav)
            row(cy + 1, hw - 4, cav)
            row(cy + 2, hw - 6, tongue)
            row(cy + 3, hw - 7, lipb)
        return out

    lip = px[cx, min(cy + 3, out.height - 1)]
    dark = tuple(int(c * 0.30) for c in lip)
    lipd = tuple(int(c * 0.52) for c in lip)
    lipb = tuple(min(255, int(c * 1.12)) for c in lip)
    tooth = (243, 238, 226)

    rows = {1: 1, 2: 2, 3: 4}[level]
    top = cy - rows // 2

    for k in range(rows):
        y = top + k
        t = abs(k - (rows - 1) / 2) / max(0.5, rows / 2)
        w = max(3, int(round(hw * math.sqrt(max(0.0, 1 - t * t)))))
        for x in range(cx - w, cx + w + 1):
            if 0 <= y < out.height and 0 <= x < out.width:
                px[x, y] = dark
        if level >= 2 and k == 0:
            for x in range(cx - w + 1, cx + w):
                if 0 <= y < out.height:
                    px[x, y] = tooth
        if k == rows - 1:
            yy = y + 1
            if 0 <= yy < out.height:
                for x in range(cx - w - 1, cx + w + 2):
                    if 0 <= x < out.width:
                        px[x, yy] = lipb

    # 上唇一道细线，宽度与开口相当
    ytop = top - 1
    if 0 <= ytop < out.height:
        w = hw - 1
        for x in range(cx - w, cx + w + 1):
            if 0 <= x < out.width:
                px[x, ytop] = lipd
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--size", type=int, default=112)
    ap.add_argument("--cx", type=int, default=56)
    ap.add_argument("--cy", type=int, default=64)
    ap.add_argument("--hw", type=int, default=8)
    ap.add_argument("--colors", type=int, default=24)
    ap.add_argument("--scale", type=int, default=672)
    ap.add_argument("--style", type=int, default=8, choices=[8, 16])
    a = ap.parse_args()

    base = Image.open(a.face).convert("RGB").resize((a.size, a.size), Image.NEAREST)
    samples, sr = read_wav(a.audio)
    env = envelope(samples, sr, a.fps)
    seq = levels(env)
    print("档位分布 闭/缝/微/大:", {k: int((seq == k).sum()) for k in range(4)}, "共", len(seq), "帧")

    tmp = tempfile.mkdtemp(prefix="pixeltalk_")
    for i, lv in enumerate(seq):
        paint_mouth(base, int(lv), a.cx, a.cy, a.hw, a.style).save(os.path.join(tmp, f"f{i:05d}.png"))

    dur = len(seq) / a.fps
    mid = os.path.join(tmp, "mid.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.fps),
        "-i", os.path.join(tmp, "f%05d.png"), "-i", a.audio,
        "-t", f"{dur:.3f}", "-c:v", "libx264", "-pix_fmt", "yuv444p",
        "-crf", "12", "-c:a", "aac", "-b:a", "192k", "-shortest", mid,
    ], check=True)

    pal = os.path.join(tmp, "pal.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mid,
                    "-vf", f"palettegen=max_colors={a.colors}:stats_mode=full", pal], check=True)
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", mid, "-i", pal,
        "-lavfi", f"scale={a.scale}:{a.scale}:flags=neighbor[a];[a][1:v]paletteuse=dither=none",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14",
        "-c:a", "copy", a.out,
    ], check=True)
    print("完成:", a.out)


if __name__ == "__main__":
    main()
