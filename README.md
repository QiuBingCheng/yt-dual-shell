# YT Dual Shell

沒有演算法推薦、沒有留言區的 YouTube 殼：只看自己手動追蹤的頻道，分成「學習」與「娛樂」兩個模式。不需要 YouTube API Key。

## 需求

- Python 3.11+
- Node.js 20.19+ 或 22.12+

## 啟動

### Windows 一鍵啟動

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

腳本會建立 `backend/.venv` 虛擬環境（不污染全域套件）、安裝依賴並啟動前後端。開啟 <http://localhost:5173>，按 Ctrl+C 結束。

### 手動啟動

後端（Windows PowerShell）：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

後端（macOS / Linux）：

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

前端（另開一個終端機）：

```bash
cd frontend
npm install
npm run dev
```

- App：<http://localhost:5173>
- API 文件：<http://localhost:8000/docs>

### Docker（選用）

```bash
docker compose up --build
```

開啟 <http://localhost:5173>。只綁定本機，不對區域網路開放。

## 使用方式

1. 「頻道管理」→ 貼上頻道網址、`@handle` 或任一支影片網址 →「解析」→ 選模式 →「新增」。
2. 按「同步最新影片」抓取新片。沒有自動排程。
3. Shorts 有兩層控制：
   - 篩選列的「隱藏 Shorts」開啟時，一律不顯示（學習模式預設開、娛樂模式預設關）。
   - 關閉時，仍會依各頻道的「過濾 Shorts」設定（預設開）。要看某頻道的 Shorts，兩者都要關閉。

## 測試

```powershell
cd backend
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest
```

不連網、使用臨時資料庫，不會動到 `data/yt_shell.db`。涵蓋網址解析、RSS 同步與網頁備援、影片篩選、刪除連鎖和 Host 防護。前端目前沒有自動化測試。

## 資料

SQLite 檔案在 `data/yt_shell.db`（首次啟動自動建立）。備份就是複製這個檔案。設定可參考 `backend/.env.example`。

資料表：`channels`、`videos`、`video_summaries`（預留給 AI 摘要）、`app_settings`（預留）。

## API

| 方法 | 路徑 | 說明 |
| --- | --- | --- |
| POST | `/api/channels/resolve` | `{"input": "@handle 或網址"}` → `channel_id`、`title`、`handle` |
| GET | `/api/channels?mode=` | 頻道列表 |
| POST | `/api/channels` | 新增並立即同步一次 |
| PATCH / DELETE | `/api/channels/{id}` | 改 `mode`、`filter_shorts`／刪除（連同影片） |
| GET | `/api/videos` | `mode`、`watched`、`hide_shorts`、`saved_only`、`limit`、`offset` |
| PATCH | `/api/videos/{id}` | `is_watched`、`is_saved` |
| POST | `/api/sync` | 在背景全部同步並立即回 202；可用 query 或 body 帶 `channel_id` |
| GET | `/api/sync` | 同步進度：`running`、`done`、`total`、`current`、各頻道結果 |

## 已知限制

- **RSS 不穩定**：YouTube 的 RSS 端點會間歇回 404/500/503（開發時實測曾全部 503）。RSS 試兩次失敗後改用網頁備援：讀頻道「影片」分頁取得清單，再讀每支新影片的播放頁取得發布時間。備援較慢、不含 Shorts（直播紀錄也可能不在清單內），YouTube 改版時可能失效。
- **只有最新約 15 支**：兩種來源都不抓完整歷史。兩次同步間隔太久、頻道又很勤更新時，中間的影片會漏掉。
- **Shorts 偵測只做一次**：偵測逾時或失敗時當作一般影片，之後不會重新判定。這個判定方式也非官方 API，YouTube 改版就可能失效。
- **頻道解析靠網頁內容**：YouTube 改版可能讓解析失效。
- **嵌入播放器**：`rel=0` 只能把片尾推薦限縮為同一頻道，無法完全移除；暫停與片尾畫面仍由 YouTube 控制。播放器以 sandbox 阻擋跳出到 YouTube 的連結。部分影片禁止嵌入，會無法播放。
- **同步是逐一處理頻道**：頻道很多或 RSS 不穩時會花較久。在背景執行並顯示進度；進度只存在記憶體，後端重啟就中斷。
- **沒有登入機制**：僅供本機單人使用，請勿直接對外開放。
- 依賴套件使用最低版本限制（前端有 `package-lock.json`，後端沒有鎖定檔）。
