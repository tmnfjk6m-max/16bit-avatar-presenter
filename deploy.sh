#!/usr/bin/env bash
# 16bit-avatar-presenter 一鍵部署
set -e
cd "$(dirname "$0")"

echo "== 1/3 建虛擬環境 =="
python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q pillow numpy

echo "== 2/3 檢查 ffmpeg =="
if command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg OK: $(ffmpeg -version | head -1)"
else
  echo "!! 未裝 ffmpeg，請先執行： brew install ffmpeg （Linux： sudo apt install ffmpeg）" >&2
  exit 1
fi

echo "== 3/3 自檢（用樣本頭像 + 靜音音軌出 1 秒片） =="
.venv/bin/python - <<'PY'
import wave, struct
w = wave.open("assets/_silence.wav", "w"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
w.writeframes(b"\x00\x00" * 16000); w.close()
print("靜音音軌已生成")
PY
.venv/bin/python scripts/pixel_perform.py --face assets/girl16_half.png --audio assets/_silence.wav \
  --out assets/_selftest.mp4 --cx 80 --cy 110 --hw 14 --deep --no-sway >/dev/null
ls -lh assets/_selftest.mp4
echo "部署完成。試跑： .venv/bin/python scripts/pixel_perform.py --face assets/girl16_half.png --audio your.wav --out out.mp4 --cx 80 --cy 110 --hw 14 --deep --no-sway"
