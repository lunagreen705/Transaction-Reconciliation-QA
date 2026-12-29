# 系統架構及需求

瀏覽器 HTML/CSS/JS → 本機 HTTP API → CSV 解析與驗證 → SQLite 原子匯入 → Python 規則與獨立 SQL → 表格、CSV。

| 表 | 主鍵 | 欄位 |
|---|---|---|
| orders | order_id | amount_cents 整數 >0，status paid/refunded |
| ledger | transaction_id | order_id，kind payment/refund，amount_cents 整數 >0 |

帳本 order_id 建索引，但不設外鍵，刻意保留孤兒交易供對帳；非生產資料庫建議。交易 ID 是冪等鍵。資料庫每表上限 20,000 筆；CSV 每檔上限 20,000 列及 2,000,000 字元，瀏覽器檔案上限 2 MB。ID 以英數起首、其餘可英數、底線、連字號，1–64 字元，避免表格公式。金額固定兩位小數、最多九位整數且大於0。UTF-8（允許 BOM）及精確欄位。

## 規則
- paid：預期一筆付款，金額等於訂單額；不應有退款。
- refunded：預期一筆付款、一筆全額退款，分別等於訂單額。
- orphan：僅帳本存在，須覆核。
- 退款總額超過支付總額另標 OVER_REFUND。
- 多個異常同時存在保留全部；沒有任何異常才 MATCH。
- 淨差額 = (實收−實退)−(應收−應退)，為零仍可能有異常。

## API
GET /、/app.js、/style.css 提供 UI。POST /api/import 使用 JSON 物件 orders 與 ledger 欄位存放 CSV 內容，成功回傳 inserted/replayed，格式或衝突 HTTP 400。GET /api/report?flag=...&q=... 回摘要、篩選資料及 SQL 一致判定；GET /api/export 使用相同條件匯出 UTF-8 BOM CSV。

匯入先解析兩檔，再 BEGIN IMMEDIATE 鎖定寫入交易；任何衝突全批回滾。報表在同一讀取交易產出 Python 與 SQL 結果。SQL 使用 CTE、條件彙總、LEFT JOIN、UNION ALL、NOT EXISTS；與 Python 逐訂單規則獨立，交叉檢核每一 (訂單 ID, 旗標)。
不呼叫外部服務；僅本機 loopback、匯入核對同源、DOM textContent 渲染、SQL 參數化。並非完整資安認證。
