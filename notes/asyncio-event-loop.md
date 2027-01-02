# Event Loop、FastAPI 與執行緒池

記錄日期：2027-01-02

## 一句話

Event Loop 是跑在**單一執行緒**裡的無限迴圈：哪個任務準備好了就推進它，遇到 `await` 就換下一個。

## 比喻：自助洗衣店的店長（只有一人）

- **同步**：衣服丟進 1 號機，站在旁邊等 40 分鐘，才處理 2 號機。
- **非同步**：啟動 1 號機就轉身做別的事；哪台「嗶嗶叫」（I/O 完成）就回去處理；沒事做就坐下休息（不耗 CPU）。

## 1. 每一輪做什麼

簡化的虛擬碼：

```python
while running:
    # 1. 等 I/O。沒有待執行的工作時在這裡休眠，直到有 I/O 完成或最近的計時器到期
    events = wait_for_io(timeout=next_timer_delay)
    ready.extend(callbacks_of(events))
    # 2. 把到期的計時器（如 asyncio.sleep）移入就緒佇列
    ready.extend(expired_timers())
    # 3. 只執行這一刻已在佇列中的工作；過程中新增的留到下一輪，避免 I/O 餓死
    for _ in range(len(ready)):
        ready.popleft()()   # 協程會執行到下一個 await
```

## 2. 三個核心

| 機制 | 說明 | 注意 |
| --- | --- | --- |
| **協作式多工** | 不會強制打斷任務，要靠 `await` 主動讓出 | 協程裡放 `time.sleep()` 或大量運算，整個迴圈就卡住 |
| **I/O 多工** | 一個執行緒同時監聽大量連線。Linux 用 `epoll`、macOS 用 `kqueue`、Windows 預設用 IOCP | 適用網路、pipe 等；**一般檔案讀寫不是非同步的** |
| **Task** | `asyncio.create_task()` 把協程排進迴圈 | 要**保留參照**，否則可能執行到一半被 GC 回收 |

## 3. Event Loop 不是天生存在的

| 環境 | 何時存在 |
| --- | --- |
| Python | 要明確啟動：`asyncio.run(main())` 或啟動 ASGI 伺服器；結束時關閉 |
| JavaScript（瀏覽器、Node.js） | 引擎自動建立。Node 在沒有待辦工作時會結束程式 |

- 不在迴圈裡呼叫 `asyncio.get_running_loop()` 會拋 `RuntimeError`。
- 伺服器沒有請求時，迴圈仍在，停在等 I/O 的地方休眠。

## 4. FastAPI：`async def` 和 `def`

Uvicorn 啟動時建立迴圈（Linux/macOS 有裝 `uvloop` 時會用它）。

| 寫法 | 在哪裡執行 | 注意 |
| --- | --- | --- |
| `async def` | 直接在 Event Loop 上 | 裡面只能用非同步套件；寫阻塞程式會卡住整個伺服器 |
| `def` | 丟到背景執行緒池，迴圈只等結果 | 適合同步的函式庫 |

### 多人同時請求的完整進出路徑

> **核心原則：無論中間有沒有經過背景執行緒，所有 HTTP 連線的接收（入口）和回應的送出（出口），從頭到尾都由 Event Loop 所在的執行緒（一般是主執行緒）控制。**

#### 情況 A：純非同步路由（`async def`）

- **1 條執行緒**靠 I/O 多工和 `await` 切換，就能同時接收、等待、回應大量連線（上千個以上）。
- 路由函式本身**不使用背景執行緒**。
- 前提：裡面沒有阻塞的程式。

```
Loop 接收 ──▶ 在 Loop 上執行（遇 await 就去處理別的請求）──▶ Loop 回應
```

#### 情況 B：同步路由（`def`）

1. **入口**：Event Loop 接下所有網路連線。
2. **分流**：同步函式交給執行緒池（預設上限 **40** 條）執行，避免卡住迴圈。同時超過 40 個時，多的在迴圈上非同步排隊。
3. **出口**：背景執行緒算完，透過跨執行緒機制（見第 6 節）把結果交回，最後仍由 **Event Loop 透過 Socket 送出 HTTP 回應**。

```
Loop 接收 ──▶ 執行緒池執行 ──▶ 結果交回 Loop ──▶ Loop 回應
```

#### 補充：`async def` 不代表完全沒用到執行緒池

情況 A 說的是**路由函式本身**。如果它依賴同步的 `def`（本專案的 `get_session` 就是），依賴的部分仍會丟到執行緒池。只有整條路徑都是非同步時，背景執行緒才完全閒置。

### 執行緒池

- 由 AnyIO 管理，預設上限 **40** 條，需要時才建立，超過就排隊。
- 受 GIL 限制：**適合 I/O**（等待時會釋放 GIL），**不適合 CPU 密集**工作（改用 `ProcessPoolExecutor` 或 Celery）。
- 要調整上限，在 `lifespan` 裡設定：

```python
from anyio import to_thread

to_thread.current_default_thread_limiter().total_tokens = 100
```

## 5. 該寫 `async def` 還是 `def`

| 函式裡做什麼 | 寫法 | 原因 |
| --- | --- | --- |
| 用非同步套件做 I/O（`await httpx`、`asyncpg`） | `async def` | 等待時讓出迴圈，不佔執行緒 |
| 很輕的記憶體運算 | `async def` | 微秒級就做完，省去切換執行緒 |
| 同步阻塞 I/O（`requests`、同步 SQLAlchemy、讀寫檔案、`time.sleep`） | `def` | 在執行緒池裡等，不卡迴圈 |
| 大量 CPU 運算（矩陣、轉檔、本地 AI 推論） | 獨立行程（`ProcessPoolExecutor`、Celery） | 受 GIL 限制，丟到執行緒仍會拖慢迴圈 |

需要 `await`、又得呼叫同步函式時：用 `async def`，把同步那段包進 `await asyncio.to_thread(...)`。

### 唯一要避開的組合

```python
# ❌ async def 裡呼叫阻塞函式：整個伺服器的請求都卡住
@app.get("/bad")
async def bad():
    return requests.get("https://example.com").json()

# ✅ 改用非同步套件
@app.get("/good-async")
async def good_async():
    async with httpx.AsyncClient() as client:
        response = await client.get("https://example.com")
    return response.json()

# ✅ 或改成 def，交給執行緒池
@app.get("/good-sync")
def good_sync():
    return requests.get("https://example.com").json()
```

## 6. 協程怎麼拿到背景執行緒的結果

協程從頭到尾都在迴圈的執行緒上，跨執行緒傳遞的是**結果和喚醒訊號**。像餐廳的震動呼叫器：

1. 迴圈建立一個 `Future`（拿呼叫器）。
2. 把同步函式丟給執行緒池（單子交給廚房）。
3. 協程 `await future`，讓出控制權。
4. 背景執行緒算完，呼叫 `loop.call_soon_threadsafe(future.set_result, result)`（按下呼叫器）。`Future` 不是執行緒安全的，不能直接寫。
5. 迴圈若在休眠會被喚醒，下一輪設定結果，協程接著執行。

## 7. 常用指令

| 指令 | 用途 |
| --- | --- |
| `asyncio.get_running_loop()` | 取得目前的迴圈 |
| `asyncio.create_task(coro)` | 讓協程在背景併發執行 |
| `await asyncio.to_thread(func, *args)` | 把阻塞函式丟到執行緒執行。用的是 asyncio 自己的執行緒池，不是 AnyIO 那 40 條 |
| `loop.call_soon_threadsafe(callback, *args)` | 從其他執行緒安全地排工作給迴圈 |

## 專案裡的實例

| 路由 | 寫法 | 為什麼 |
| --- | --- | --- |
| 查詢影片、更新影片、列出／修改／刪除頻道 | `def` | 只做同步的資料庫操作 |
| 解析頻道、新增頻道 | `async def` | 要 `await` 抓 YouTube |
| 啟動同步 | `async def` | `create_task` 需要執行中的迴圈 |
| 查詢同步進度 | `async def` | 只讀記憶體裡的狀態 |

**背景同步**（[sync_job.py](../backend/app/services/sync_job.py) 的 `start`）：

- `asyncio.create_task(...)` 讓同步在背景跑，API 立刻回應。
- `_task` 保留參照，就是上面說的防 GC。
- 呼叫它的路由（[sync.py](../backend/app/routers/sync.py) 的 `start_sync`）**必須是 `async def`**。寫成 `def` 會跑到執行緒池，那裡沒有執行中的迴圈，`create_task` 會出錯。

**一個可以改進的地方**：`async def` 裡使用同步的 SQLite `Session`（例如 [rss_sync.py](../backend/app/services/rss_sync.py)），查詢時會短暫卡住迴圈。目前資料量小，影響不大。

相關筆記：[asyncio.Semaphore](asyncio-semaphore.md)
