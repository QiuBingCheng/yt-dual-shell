# API 回應格式與資料表分離

記錄日期：2027-01-02

## 重點

| | Model（[models.py](../backend/app/models.py)） | Schema（[schemas.py](../backend/app/schemas.py)） |
| --- | --- | --- |
| 描述什麼 | 資料怎麼**存**：資料表、主外鍵、索引、`CASCADE` | 資料怎麼**傳**：Request/Response 欄位、驗證規則、`/docs` 規格 |
| 生命週期 | 跟著資料庫和 `Session` | 跟著單次請求 |

## 範例

[sync.py](../backend/app/routers/sync.py)（節錄）：

```python
@router.post("", response_model=SyncResponse)
async def sync(...):
    results = await sync_channels(session, ids)
    return SyncResponse(new_videos=sum(r.new_videos for r in results), channels=results)
```

## 為什麼不直接回傳 Model

1. **結構不同**：`SyncResponse` 是彙總結果（`new_videos` + `channels`），不對應任何一張表。`VideoRead` 也多了 `videos` 表沒有的 `channel_title`。
2. **安全與邊界**：避免內部欄位外洩；使用 ORM 關聯時，也避免延遲載入（lazy loading）或 `Session` 關閉後序列化出錯。本專案目前沒有定義關聯。
3. **解耦**：資料表改版（Migration）不會直接破壞前端依賴的格式。

Schema 也能做輸出轉換，例如 `UtcDatetime` 會替資料庫裡不含時區的時間補上 UTC。

## 如果改用原生 SQL

沒有 ORM 物件可以直接當 JSON 用，查詢拿到的多半是 `Row`、`dict` 或 `tuple`，Schema（搭配 `response_model`）就成為轉型和過濾的主要關卡。

| 面向 | ORM / SQLModel | 原生 SQL ＋ Pydantic Schema |
| --- | --- | --- |
| 強項 | 關聯操作、CRUD 開發快 | 複雜 `JOIN`、CTE、視窗函式、報表彙總 |
| Schema 的角色 | 隔離內部欄位、避開 lazy loading 問題 | 防止 `SELECT *` 的欄位外流、統一型別與別名 |
| 安全重點 | 預設就是參數化查詢 | 一定要用 bind parameters，不可字串拼接（SQL 注入） |
