# `asyncio.Semaphore`

記錄日期：2027-01-02

## 一句話

**有名額上限的閘門**：`Semaphore(5)` 代表最多 5 個任務同時通過。

## 和 `asyncio.Lock` 的差別

| | `asyncio.Lock` | `asyncio.Semaphore(N)` |
| --- | --- | --- |
| 同時可進入 | 1 個 | 最多 `N` 個 |
| 用途 | 保護臨界區（互斥） | 限制並行量：外部 API、連線池、頻寬 |

它限制的是**同時進行的數量**，不是每秒的請求次數。

## 執行流程

例：12 支新影片、`Semaphore(5)`。

1. `gather` 同時排程 12 個 `detect()`。
2. 前 5 個拿到名額，發出 `HEAD` 請求；其餘 7 個停在 `async with` 非同步等待，不卡住事件迴圈。
3. 有 1 個離開 `async with`，名額就空出來，第 6 個補上，直到全部完成。

```python
limit = asyncio.Semaphore(5)

async def detect(video_id: str) -> bool:
    async with limit:
        return await is_short_video(client, video_id)

shorts = await asyncio.gather(*(detect(e["id"]) for e in fresh))
```

## 專案裡的用法

| 位置 | 工具 | 目的 |
| --- | --- | --- |
| [rss_sync.py](../backend/app/services/rss_sync.py) | `Semaphore(5)` | 限制 Shorts 偵測的並行數 |
| [page_fallback.py](../backend/app/services/page_fallback.py) | `Semaphore(3)` | 限制同時讀取的播放頁數 |
| [rss_sync.py](../backend/app/services/rss_sync.py) | `Lock` | 一次只跑一個同步，避免重複寫入 |
