# CORS、TrustedHost 與 Host 標頭

記錄日期：2027-01-01

## 重點

| | `CORSMiddleware` | `TrustedHostMiddleware` |
| --- | --- | --- |
| 檢查什麼 | `Origin` 標頭、預檢請求（`OPTIONS`） | `Host` 標頭 |
| 誰執行阻擋 | **瀏覽器** | **API 伺服器** |
| 不符合時 | JS 讀不到回應，Console 報錯 | 直接回 `400 Bad Request` |
| Postman / `curl` | 不受限制 | 一樣要通過檢查（但 `Host` 可自行填寫） |

兩者都**不是身分驗證**。後端無法真正分辨請求來自瀏覽器還是工具，因為工具可以偽造任何標頭；差別在於誰強制執行規則。

## 1. 專案中的設定

[main.py](../backend/app/main.py)：

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=_env_list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
# API 沒有登入機制，只接受本機 Host 以防 DNS rebinding
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=_env_list("ALLOWED_HOSTS", "localhost,127.0.0.1"),
)
```

## 2. 兩個 Middleware

### `CORSMiddleware`

- 依 `Origin` 判斷，回傳 `Access-Control-*` 標頭，由瀏覽器決定放不放行。
- 被擋時，請求**有沒有執行**要看類型：
  - **簡單請求**（如一般 `GET`、沒有 body 的 `POST`）：請求已送達並執行，只是 JS 讀不到回應。
  - **需要預檢的請求**（如 `PATCH`、`DELETE`、JSON 的 `POST`）：先送 `OPTIONS`，沒通過就**不會送出**真正的請求。

### `TrustedHostMiddleware`

- **只看 `Host`**，不看 `X-Forwarded-Host`；不在白名單就回 `400`（比對時忽略埠號）。
- 它**不是**用來區分 Postman 和瀏覽器（工具可以填一模一樣的 `Host`）。實際效果：
  - 在進到業務邏輯前擋掉非預期的主機名稱（設定錯的代理、舊網域、掃描器）。
  - 如果程式用 `Host` 組重導向網址、回呼連結或快取鍵，白名單能避免被導向錯誤主機或快取汙染。
  - 防 **DNS rebinding**：惡意網站讓自己的網域改指向 `127.0.0.1`，瀏覽器會當成同源，CORS 擋不住；但 `Host` 仍是惡意網域，會被這層擋下。白名單裡有 `localhost`、`127.0.0.1` **不影響**這個防護。
- 擋不住的情況（rebinding 以外）：能直接連到後端、又自己填合法 `Host` 的人。這要靠只綁定 `127.0.0.1`、網路隔離或登入驗證。

## 3. 跨來源（Cross-Origin）

來源（Origin）＝ **協定（Scheme）＋主機（Host）＋埠號（Port）**，任一不同就是跨來源。例如 `localhost:5173` 呼叫 `127.0.0.1:8000`。

### 用代理避開 CORS

瀏覽器全程只跟**前端所在的網址**講話，跨到後端的是中間的代理，所以**平常用不到 CORS**。

```
瀏覽器 ──同源──▶ localhost:5173/api/videos（Vite 或 Nginx）──代理轉發──▶ 後端
```

| 環境 | 代理 | 轉發目標 |
| --- | --- | --- |
| 本機開發 | Vite dev server | `http://127.0.0.1:8000` |
| Docker 部署 | Nginx | `http://backend:8000`（Docker 內部網路） |

- 前端用相對路徑 `fetch("/api/videos")`，協定＋主機＋埠號和頁面相同，瀏覽器認定同源。
- 同源政策是**瀏覽器**的規則，代理到後端是伺服器對伺服器，不受它管。
- 沒有代理、由瀏覽器直接從 `localhost:5173` 呼叫 `127.0.0.1:8000` 時，才需要 CORS。

## 4. 網域、`Host`、`X-Forwarded-Host`

| 項目 | 說明 | 備註 |
| --- | --- | --- |
| 網域（Domain） | DNS 裡的名稱，如 `api.example.com` | 不含協定、埠號、路徑 |
| `Host` 標頭 | 請求的目標主機，可含 `:port`，也可以是 IP 或 `localhost` | `TrustedHostMiddleware` 檢查它 |
| `X-Forwarded-Host` | 慣例欄位，保存原始的對外 Host | 代理不會自動加，需明確覆寫以防偽造 |

## 5. Nginx 轉發與 `Host`

**原則：讓後端收到的 `Host` 落在 `ALLOWED_HOSTS` 裡。**

沒有設定 `proxy_set_header Host` 時，`Host` 會變成上游位址（例如 `backend:8000`）。如果白名單只有 `api.example.com`，請求就會被回 `400`。

| 做法 | Nginx 設定 | `ALLOWED_HOSTS` | 適合情境 |
| --- | --- | --- | --- |
| **保留對外 Host**（正式環境建議） | `proxy_set_header Host $host;` | 對外網域，如 `api.example.com` | 驗證有意義，日誌和路由反映真實入口 |
| 改成固定的內部名稱 | `proxy_set_header Host backend;` | 包含該名稱 | 後端檢查不到真實入口，Nginx 要自己擋，且後端不可直接對外 |

保留對外 Host 的常見寫法，順便覆寫 `X-Forwarded-*` 以防客戶端偽造：

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
```

**本專案**用的是第二種：[nginx.conf](../frontend/nginx.conf) 固定寫 `Host localhost`，並用 `server_name` 在 Nginx 這層拒絕非本機的 Host。只供本機使用、後端沒有對外開放埠號，所以可行。後端沒有讀 `X-Forwarded-*`。
