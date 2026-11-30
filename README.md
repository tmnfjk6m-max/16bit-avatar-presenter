# 16 位元頭像口播虛擬人物創作流程

用 **一張 16-bit 像素頭像 + 一段人聲**，在本地合成會開口說話的虛擬人物口播影片。不需雲端 GPU、不需 Wav2Lip、不需 API 金鑰。

> 授權：MIT｜平台：macOS / Linux（Python 3.10+、ffmpeg）｜作者：省墨山人（承文，字子約）

![嘴型疊線比對](examples/final6.png)

---

## 一、這是什麼

- **聲音**：任意 TTS 產出的 wav/mp3（本文以即夢 TTS 為例）。
- **形象**：Seedream 生成 16-bit 像素頭像 → 壓成 160 網格 / 96 色。
- **動畫**：程式直接在像素網格上「畫嘴」，嘴型由音量 RMS、音高、停頓共同決定；不重繪整臉，故不會糊、不會接縫。
- **輸出**：`160×160` 放大整數倍的 mp4，可直上抖音。

## 二、部署（三步）

```bash
# 1. 取得程式
git clone https://github.com/tmnfjk6m-max/16bit-avatar-presenter.git
cd 16bit-avatar-presenter

# 2. 一次裝好（自建 venv、檢查 ffmpeg）
bash deploy.sh

# 3. 出片：頭像 + 人聲 → 影片
.venv/bin/python scripts/pixel_perform.py \
  --face assets/girl16_half.png \
  --audio my_voice.wav \
  --out out.mp4 \
  --cx 80 --cy 110 --hw 14 --deep --no-sway
```

`deploy.sh` 會做三件事：建 `.venv`、裝 `pillow numpy`、檢查 `ffmpeg`；缺 ffmpeg 時給 `brew install ffmpeg` 提示。

### 參數一覽

| 參數 | 意義 | 建議 |
|---|---|---|
| `--face` | 頭像路徑（任意尺寸，內部壓 160 網格 96 色） | 半身、正臉、唇不受遮 |
| `--audio` | 人聲（wav/mp3） | 5 字/秒左右最自然 |
| `--cx --cy` | 嘴中心格坐標（160 網格） | 用下方「定標法」量 |
| `--hw` | 嘴半寬；繪寬 = `2*(hw-6)+1` | 見鐵律 |
| `--deep` | 深色口腔（暗紅＋齒白） | 真人比例臉建議開 |
| `--no-sway` | 關閉句讀左右側擺 | 怕漂格時開 |

## 三、嘴型定標法（本專案最關鍵的一步）

**鐵律：目測唇寬永遠偏大約 15%，實際取目測 × 0.85。**

1. 把頭像壓成 160 網格，裁唇部 48×32 格，放大 **16 倍**，每格一條細線、每五格紅線並標絕對坐標（`scripts` 未附此圖者，可照 `docs/嘴型定標.md` 三行 PIL 代碼自製）。
2. 在放大圖上數出唇的左端格 `L`、右端格 `R`，得 `cx=(L+R)/2`、真唇寬 `R-L+1`。
3. 反推 `hw = (真唇寬 - 1) / 2 + 6`；**女像再收一成**，男像可留一格餘裕。
4. 出片後抽一幀疊線核對，偏差以「格」為單位修，不以像素。

### 已驗證坐標（160 網格，半身圖）

| 形象 | cx | cy | hw | 繪寬 | 唇實寬 |
|---|---|---|---|---|---|
| 甜妹（女，18–25） | 80 | 110 | 14 | 17 格 | 18 格 |
| 老爺子（男，70–90，白鬚） | 80 | 95 | 16 | 21 格 | 20 格 |

### 兩個必踩的坑

- **白鬚老者**：唇不在「上鬚下緣到下鬚上緣的空隙中點」，取中點必墜 6–16 格壓到下鬚；唇在**髭正下方的暗紅帶**。
- **臉微側**：唇中線 ≠ 臉中線，別拿臉中線當 `cx`，否則右偏 3–4 格。

## 四、完整七步流程（可照抄）

1. **截對話框**：把與 AI 的關鍵對話截圖（教學/記錄素材）。
2. **截產品過程**：定標圖、疊線圖、終端命令各留一張。
3. **出片**：女聲預設（甜妹台灣腔、5 字/秒 ±10%）＋ 女像。
4. **上抖音**：`creator.douyin.com/creator-micro/content/upload` 選影片上傳，標題 ≤20 字，描述帶三話題。
5. **投稿活動**：活動頁「立即投稿」，填作品名（≤30 字）、創作說明（≤1000 字）、**封面必附**。
6. **丟 GitHub 公有倉庫**：`gh repo create <name> --public --source=. --push`。
7. **片中宣傳部署法**：口播詞裡念出倉庫地址與三步部署，觀眾可自建。

## 五、目錄

```
scripts/   pixel_perform.py（表演版）、pixel_talk.py（簡版）
           gen_avatar.py（壓圖）、mouth_refine.py / mouth_recursive.py（尋唇輔助）
assets/    半身頭像樣本（女、老者）
examples/  定標放大圖、疊線比對圖
skill/     SKILL.md（給 AI Agent 用的流程卡）
docs/      嘴型定標詳解
deploy.sh  一鍵安裝
```

## 六、致謝與邊界

- 只適用**像素/卡通臉**；寫實人臉請走 Wav2Lip 一類模型。
- 音色與文案的版權、平台規則，由使用者自負；本專案不含任何 TTS 憑證。
- 授權 MIT，歡迎 PR 補更多形象的定標值。

## 改進建議 / Feedback

此倉長期開放改進窗口，舉凡錯漏、功能、用法與文件之議，皆樂於收受。填表時於「這是哪一個專案」選本倉即可；選單最末有「其他」，可自由填寫。

- **[填寫改進意見表單](https://ecny0csqbqji.feishu.cn/share/base/shrcnwH7uzeamx0a1tLhLMfnfuc)**
- **[全部專案總覽](https://tmnfjk6m-max.github.io/project-feedback/)**

Suggestions are welcome through the Feishu feedback form: https://ecny0csqbqji.feishu.cn/share/base/shrcnwH7uzeamx0a1tLhLMfnfuc
