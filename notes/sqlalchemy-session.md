# Session：Identity Map、flush、commit

記錄日期：2027-01-02

## 比喻：一張工作桌

- **Identity Map**：桌上的**名冊**。同一個 `Session` 裡，同一個主鍵只對應一個 Python 物件。
- **`flush()`**：把桌上的草稿**送進目前這筆交易**（發出 SQL、檢查約束），但還沒蓋章。
- **`commit()`**：**蓋章定案**。其他連線看得到，交易鎖定釋放。

## 流程範例

假設 `UC_1` 已在資料庫裡：

```python
with Session(engine) as session:
    # 1. 同一主鍵查兩次，拿到同一個物件（第二次不查資料庫）
    c1 = session.get(Channel, "UC_1")
    c2 = session.get(Channel, "UC_1")
    assert c1 is c2

    # 2. 修改屬性：先記在 Session（dirty），還沒送 SQL
    c1.title = "新頻道名稱"

    # 3. 新增：pending 狀態，還沒寫入
    session.add(Channel(id="UC_2", title="第二頻道", mode="learning"))

    # 4. flush：送出 UPDATE 和 INSERT
    #    同一個 Session 看得到，其他連線通常還看不到
    session.flush()

    # 5. 這時出錯或呼叫 rollback()，已 flush 的變更也一起撤銷

    # 6. commit：正式提交
    session.commit()
```

## 差異對照

| | Identity Map | `flush()` | `commit()` |
| --- | --- | --- | --- |
| 本質 | 記憶體裡的物件對照表 | 把 ORM 狀態寫進目前交易 | 結束交易並永久保存 |
| 其他 Session 看得到 | 否 | 通常否（交易未提交） | 是（依隔離等級） |
| 能否 `rollback()` | 不適用 | 可以 | 不行 |
| 何時發生 | 查詢載入物件時；新物件在 flush 後加入 | 手動呼叫、`commit()` 前、查詢前（autoflush） | 明確呼叫 `commit()` |

## 實務重點

- 一般 CRUD 不用自己 `flush()`，`commit()` 會先做。只有需要提早拿到資料庫產生的值，或提早檢查約束時才用。
- `commit()` 後物件預設會**過期**，下次存取會重新讀資料庫。`session.refresh(obj)` 是立刻重讀。
- **不要跨請求共用 Session**。`get_session()` 用 `yield` 讓每個請求各有一個。

## 專案裡的實例

[rss_sync.py](../backend/app/services/rss_sync.py) 抓完網路資料後，先 `session.expire_all()` 再查一次頻道。抓取期間頻道可能已被刪除，不清掉快取的話，`session.get` 會直接回傳 Identity Map 裡的舊物件。
