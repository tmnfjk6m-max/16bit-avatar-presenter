---
name: 16bit-avatar-presenter-flow
description: "16 位元頭像口播虛擬人物創作流程：像素頭像＋人聲，本地繪嘴合成對嘴影片，附嘴型定標法、抖音發布、活動投稿、GitHub 開源與片內部署宣傳七步。用戶要做 16bit 像素數字人口播、把配音貼到人物形象、量唇位對嘴、或把整套流程開源成 Skill 時使用。"
metadata:
  display_name: 16 位元頭像口播虛擬人物創作流程
  repository: https://github.com/tmnfjk6m-max/16bit-avatar-presenter
---

# 16 位元頭像口播虛擬人物創作流程

> 公開倉庫：`https://github.com/tmnfjk6m-max/16bit-avatar-presenter`（MIT）
> 七步全鏈：截對話 → 截過程 → 出片（女預設）→ 抖音發布 → 活動投稿 → 開源上架 → 片內宣傳部署。

## 〇、硬規則

1. **只適用像素／卡通臉**。寫實人臉走 Wav2Lip 一類模型，卡通臉用本流程，勿混用。
2. **嘴型以「格」為單位調**，不用像素。繪寬 = `2*(hw-6)+1`，故 `hw = (真唇寬-1)/2 + 6`。
3. **目測唇寬恆偏大約 15%**，實測取目測 ×0.85；女像再收一成。
4. **必在 16 倍放大格線圖上定標**（每格 16px、每五格紅線並標絕對坐標），禁在 160 網格原尺度肉眼看。
5. 音色↔形象配對：甜妹台灣腔（女 18–25）→ 女像；威嚴老爺子（男 70–90）→ 白鬚男像；音高隨齡降。
6. 現成坐標（160 網格，半身圖）：甜妹 `80 / 110 / 14`（繪 17 格）；老者 `80 / 95 / 16`（繪 21 格）。
7. 老者唇位：**髭正下方暗紅帶**，非「上鬚下緣至下鬚上緣空隙中點」（取中點必墜 6–16 格）。
8. 臉微側時唇中線 ≠ 臉中線，勿拿臉中線當 `cx`。

## 一、第一步：截對話框

- 截 AI 對話的關鍵往來（需求 → 試錯 → 定案），作教學與說明素材。
- 存 `work/shots/01_dialog.png`；截前去識別標、去手機號與 UID。
- macOS：`screencapture -x -o 01_dialog.png`（全屏）；要單窗用 `-w`。

## 二、第二步：截產品過程

至少三張，缺一則說明不成立：

1. `02_zoom.png`：16 倍格線定標圖（唇區 48×32 格）。
2. `03_overlay.png`：出片抽幀疊線圖（黑線壓唇帶中央）。
3. `04_terminal.png`：終端命令與 `deploy.sh` 自檢輸出。

## 三、第三步：出片（女性預設）

```bash
# 音：即夢 legacy_tts + 台灣腔甜妹 7595862579407229467（≤300 字）
dreamina-canvas node create audio --project-id '<canvas>' --mode tts --model legacy_tts \
  --voice-id 7595862579407229467 --title '<標題>' --prompt '<文案>' --run --non-interactive --format json
dreamina-canvas operation wait '<submitId>' --project-id '<canvas>' --format json
dreamina-canvas resource download '<resourceId>' --project-id '<canvas>' --output voice.mp3 --format json

# 語速：原速約 3.3 字/秒，目標 5 字/秒 ±10% → atempo 1.4（勿超 1.5，會失真）
ffmpeg -y -v error -i voice.mp3 -filter:a "atempo=1.40,loudnorm=I=-16:TP=-1.5:LRA=11" -ar 44100 -ac 1 voice_5cps.wav

# 影：像素頭像 + 人聲 → 640×640 mp4
.venv/bin/python scripts/pixel_perform.py --face assets/girl16_half.png --audio voice_5cps.wav \
  --out promo.mp4 --cx 80 --cy 110 --hw 14 --deep --no-sway
```

驗片三步：`ffprobe` 看時長／尺寸 → 抽一幀疊線核唇位 → 聽感或 whisper 抽檢一句。

## 四、第四步：抖音發布

- 入口 `https://creator.douyin.com/creator-micro/content/upload`，選「發布視頻」。
- 影片上傳用**第 1 個** `input[type=file]`（第 2 個才是圖文）。
- 標題 **≤20 字**；描述用 `click()` 後 `type(text,{delay:20})` 逐字輸入，`fill()` 對富文本框無效。
- 三話題（不可替換）：`#豆包工作`、`#豆包工作入职礼`、`#自从我开始用豆包工作`。
- 發布後取 `aweme_id`，公開連結 `https://www.douyin.com/video/<aweme_id>`，新分頁驗證可讀。

## 五、第五步：活動投稿（豆友絕活）

- 活動頁 →「立即投稿」；表單在第三層 iframe，用 `page.frames()[i].evaluate`。
- 第一頁：作品名 ≤30 字、創作說明 ≤1000 字、**封面必附**（1080×1440，`NN.png`，≤30MB）。
- 「繼續」按鈕 `locator.click()` 無效，須 frame 內 DOM click。
- 第二頁：姓名、手機、豆包 UID、只勾抖音、填公開連結與首發日期、勾同意，按「提交投稿」。
- 成功語：「投稿已保存，可在「我的投稿」中查看。」→ 截圖存證，狀態應為「待审核（已收到）」。

## 六、第六步：開源上架 GitHub 公有倉庫

```bash
gh repo create 16bit-avatar-presenter --public --source=. --remote=origin --push \
  --description "16-bit 像素頭像口播虛擬人物：本地繪嘴合成對嘴影片，含嘴型定標法與七步創作流程"
```

- 倉庫結構：`scripts/`（四支 py）、`assets/`（半身頭像）、`examples/`（定標與疊線圖）、`skill/`（本文件）、`docs/嘴型定標.md`、`deploy.sh`、`LICENSE`、`README.md`。
- 大檔（`.venv`、Wav2Lip、成片）不入庫，寫進 `.gitignore`。
- 推送後回覆須附倉庫與 Release 連結。

## 七、第七步：片內宣傳部署法

口播詞固定三段，約 40 秒（5 字/秒）：

1. **鉤子**：一張像素頭像＋一段人聲＝會說話的虛擬人物，全程本地、無雲端、無 API 金鑰。
2. **方法**：關鍵是嘴對準——放大十六倍畫格線，一格一格量唇寬，記住目測永遠偏寬一成五。
3. **召喚**：原始碼在 GitHub，搜尋 `16bit-avatar-presenter`；部署三步 `clone` → `bash deploy.sh` → 出片。

禁忌：不唸長網址（改唸倉庫名）；不在片中承諾積分、收益或平台審核結果。

## 八、交付清單

- [ ] `work/shots/` 四張截圖
- [ ] `promo.mp4`（640×640，時長≈字數/5）
- [ ] 抖音連結可公開讀
- [ ] 投稿成功截圖 + 封面已掛
- [ ] GitHub 公有倉庫可 clone，`deploy.sh` 自檢通過
- [ ] 片中三段口播齊備
