#!/usr/bin/env python3
"""16-bit 头像表演版：口型、眉、眼、头位皆随语音特性而动。

用法：
  python3 pixel_perform.py --face 头像.png --audio 旁白.wav --out 成片.mp4 \
      [--fps 12] [--size 160] [--colors 96] [--scale 640] [--debug]

语音特性映射：
  RMS  → 口型开合、头位升降
  音高 → 口型额外一档（高音更张）
  重音 → 抬眉（高于滑动均值 1.6 倍）
  停顿 → 闭口、眉落、偶眨眼
  节拍 → 每四秒一眨，句读交替微侧
"""
import argparse, math, os, subprocess, tempfile, wave
import numpy as np
from PIL import Image

# 以 160 网格为准的部件坐标（x1, y1, x2, y2）
BROWS = [(44, 54, 66, 61), (86, 52, 106, 59)]
EYES = [(49, 63, 67, 71), (86, 62, 104, 70)]
MOUTH = (80, 106, 12)  # 运行时由 --cx/--cy/--hw 覆盖


def read_wav(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit("需 16-bit PCM wav")
        sr, n, raw = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    d = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if n > 1:
        d = d.reshape(-1, n).mean(axis=1)
    return d / 32768.0, sr


def features(samples, sr, fps):
    hop = max(1, int(round(sr / fps)))
    rms, pitch = [], []
    for i in range(0, max(1, len(samples) - hop + 1), hop):
        s = samples[i:i + hop]
        rms.append(float(np.sqrt(np.mean(s ** 2))))
        s2 = s - s.mean()
        ac = np.correlate(s2, s2, "full")[len(s2) - 1:]
        lo, hi = int(sr / 400), int(sr / 80)
        p = 0.0
        if hi < len(ac):
            k = int(np.argmax(ac[lo:hi])) + lo
            if ac[k] > 0.3 * max(ac[0], 1e-9):
                p = sr / k
        pitch.append(p)
    return np.array(rms), np.array(pitch)


def avg_color(img, box):
    x1, y1, x2, y2 = box
    return tuple(np.asarray(img.crop((x1, y1, x2, y2))).reshape(-1, 3).mean(axis=0).astype(int))


def shift(img, dx, dy, bg):
    w, h = img.size
    out = Image.new("RGB", (w, h), bg)
    out.paste(img, (dx, dy))
    return out


def raise_brow(img, box, px=1, skin=(210, 160, 130)):
    """只把眉部深色像素上移，原处以其下方像素补，不引入色块。"""
    a = np.array(img)
    x1, y1, x2, y2 = box
    region = a[y1:y2, x1:x2].copy()
    lum = region.mean(axis=2)
    mask = lum < np.percentile(lum, 22)
    a[y1:y2, x1:x2] = a[y2:y2 + 1, x1:x2]
    upper = a[y1 - px:y2 - px, x1:x2].copy()
    upper[mask] = region[mask]
    a[y1 - px:y2 - px, x1:x2] = upper
    return Image.fromarray(a)


def blink(img, box, skin=(205, 152, 128), lid=(60, 40, 35)):
    """眼皮下压：整眼区以其上一行肤色覆盖，中间一道睫线。"""
    a = np.array(img)
    x1, y1, x2, y2 = box
    side = a[y1:y2, max(0, x1 - 3):x1].reshape(-1, 3).mean(axis=0).astype(np.uint8)
    a[y1:y2, x1:x2] = side
    a[y1 + (y2 - y1) // 2 - 1, x1 + 1:x2 - 1] = side
    a[y1 + (y2 - y1) // 2, x1 + 1:x2 - 1] = lid
    return Image.fromarray(a)


DEEP = False
NOSWAY = False


def paint_mouth16(img, level, cx, cy, hw):
    if level == 0:
        return img
    out = img.copy()
    px = out.load()
    if DEEP:
        cav, lipd, tooth = (42, 12, 16), (22, 6, 8), (238, 234, 210)
        tongue, lipb = (110, 34, 36), (196, 132, 104)
    else:
        cav, lipd, tooth = (78, 30, 34), (48, 20, 18), (230, 212, 180)
        tongue, lipb = (120, 48, 48), (200, 150, 120)

    def row(y, half, col):
        for x in range(cx - half, cx + half + 1):
            if 0 <= y < out.height and 0 <= x < out.width:
                px[x, y] = col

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


def render(base, rms, pitch, fps, size, debug=False, use_brow=False, use_blink=False):
    n = len(rms)
    ref = max(np.percentile(rms, 92), 1e-6)
    rel = rms / ref
    pm = pitch[pitch > 0]
    p_med = float(np.median(pm)) if len(pm) else 120.0
    voiced = rms > 0.012

    # 停顿分段，供侧摆与眉落
    pause = np.zeros(n, dtype=bool)
    quiet_run = 0
    for i in range(n):
        quiet_run = quiet_run + 1 if not voiced[i] else 0
        pause[i] = quiet_run >= 2

    seq, wext, brow, eye, dy, dx = [], [], np.zeros(n, int), np.zeros(n, int), np.zeros(n, int), np.zeros(n, int)

    # 重音：高于局部均值 1.6 倍
    for i in range(n):
        lo, hi = max(0, i - 8), min(n, i + 8)
        loc = max(np.mean(rel[lo:hi]), 1e-6)
        if use_brow and voiced[i] and rel[i] > 1.55 * loc and rel[i] > 0.45:
            brow[i:i + 3] = 1

    # 眨眼：每 4 秒一次；停顿满 0.3 秒也眨
    for i in (range(6, n, int(fps * 4)) if use_blink else []):
        eye[i:i + 2] = 1
    for i in range(2, n - 1):
        if use_blink and pause[i] and pause[i + 1] and not pause[i - 1] and (i % (fps * 3) < 2):
            eye[i:i + 2] = 1

    # 句读侧摆：遇停顿转向另一端
    side = 1
    for i in range(n):
        if pause[i] and not pause[i - 1]:
            side = -side
        dx[i] = side if (voiced[i] and not NOSWAY) else 0

    for i in range(n):
        r = float(rel[i])
        p = float(pitch[i])
        lv = 0
        if voiced[i]:
            lv = 1 if r < 0.30 else (2 if r < 0.62 else 3)
            if p > p_med * 1.12 and lv < 3:
                lv += 1
        if brow[i]:
            lv = min(3, lv + 1) if lv else lv
        dy[i] = -1 if (voiced[i] and r > 0.72) else 0
        seq.append(lv)
        wext.append(1 if (voiced[i] and p > p_med * 1.25 and lv >= 2) else 0)

    if debug:
        states = [("静", dict(lv=0, b=0, e=0, dy=0, dx=0)),
                  ("抬眉", dict(lv=0, b=1, e=0, dy=0, dx=0)),
                  ("闭眼", dict(lv=0, b=0, e=1, dy=0, dx=0)),
                  ("言", dict(lv=3, b=1, e=0, dy=-1, dx=1))]
        tiles = []
        for name, s in states:
            im = base
            if s["b"]:
                for b in BROWS:
                    im = raise_brow(im, b, 1)
            if s["e"]:
                for e in EYES:
                    im = blink(im, e)
            im = paint_mouth16(im, s["lv"], MOUTH[0], MOUTH[1], MOUTH[2])
            im = shift(im, s["dx"], s["dy"], bgcolor(base))
            tiles.append((name, im))
        S = 4
        W = size * S * len(tiles) + 10 * (len(tiles) - 1)
        can = Image.new("RGB", (W, size * S), (245, 245, 245))
        for k, (_, im) in enumerate(tiles):
            can.paste(im.resize((size * S, size * S), Image.NEAREST), (k * (size * S + 10), 0))
        can.save("test/perform_states.png")
        print("已出状态图 test/perform_states.png")

    return seq, wext, brow, eye, dy, dx


def bgcolor(img):
    return img.getpixel((2, 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--size", type=int, default=160)
    ap.add_argument("--colors", type=int, default=96)
    ap.add_argument("--scale", type=int, default=640)
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--cx", type=int, default=None, help="嘴中心 x（网格坐标）")
    ap.add_argument("--cy", type=int, default=None, help="嘴中心 y")
    ap.add_argument("--hw", type=int, default=None, help="嘴半径")
    ap.add_argument("--brow", type=int, default=0)
    ap.add_argument("--blink", type=int, default=0)
    ap.add_argument("--deep", action="store_true", help="加深口部配色，增强对比")
    ap.add_argument("--no-sway", action="store_true", help="关闭句读左右侧摆，防嘴位漂移")
    a = ap.parse_args()
    global MOUTH, DEEP, NOSWAY
    DEEP = a.deep
    NOSWAY = a.no_sway
    MOUTH = (a.cx if a.cx is not None else MOUTH[0],
             a.cy if a.cy is not None else MOUTH[1],
             a.hw if a.hw is not None else MOUTH[2])

    base = Image.open(a.face).convert("RGB").resize((a.size, a.size), Image.NEAREST)
    samples, sr = read_wav(a.audio)
    rms, pitch = features(samples, sr, a.fps)
    seq, wext, brow, eye, dy, dx = render(base, rms, pitch, a.fps, a.size, a.debug, a.brow, a.blink)
    if a.debug:
        return

    print("档位分布:", {k: seq.count(k) for k in range(4)},
          "抬眉帧", int(brow.sum()), "眨眼帧", int(eye.sum()), "共", len(seq))

    tmp = tempfile.mkdtemp(prefix="pix16perf_")
    for i, lv in enumerate(seq):
        im = base
        if brow[i]:
            for b in BROWS:
                im = raise_brow(im, b, 1)
        if eye[i]:
            for e in EYES:
                im = blink(im, e)
        im = paint_mouth16(im, lv, MOUTH[0], MOUTH[1], MOUTH[2] + wext[i])
        im = shift(im, int(dx[i]), int(dy[i]), bgcolor(base))
        im.save(os.path.join(tmp, f"f{i:05d}.png"))

    dur = len(seq) / a.fps
    mid = os.path.join(tmp, "mid.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(a.fps),
                    "-i", os.path.join(tmp, "f%05d.png"), "-i", a.audio,
                    "-t", f"{dur:.3f}", "-c:v", "libx264", "-pix_fmt", "yuv444p",
                    "-crf", "12", "-c:a", "aac", "-b:a", "192k", "-shortest", mid], check=True)
    pal = os.path.join(tmp, "pal.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mid,
                    "-vf", f"palettegen=max_colors={a.colors}:stats_mode=full", pal], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mid, "-i", pal,
                    "-lavfi", f"scale={a.scale}:{a.scale}:flags=neighbor[a];[a][1:v]paletteuse=dither=none",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "14",
                    "-c:a", "copy", a.out], check=True)
    print("完成:", a.out)


if __name__ == "__main__":
    main()
