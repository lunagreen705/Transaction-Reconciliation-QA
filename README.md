# Transaction Reconciliation QA｜交易對帳與例外檢查工作台

金融科技／初階軟體測試工程師作品：用 Python、SQLite、SQL 與純前端，重現付款、退款與交易重試造成的帳務例外，提供可稽核的對帳結果。

**只使用合成 CSV；不連銀行、支付平台、真實帳戶或外部服務。** 本機工具，不是金融交易或正式會計系統。

## 功能
- 嚴格解析訂單與帳本 CSV，金額以整數分儲存，避免浮點計算誤差。
- 相同 ID 相同內容略過；同 ID 不同內容整批回滾。
- 檢查漏付款、重複付款、金額差異、缺退款、未預期退款、重複退款、退款金額差異、超額退款及無訂單帳本。
- Python 規則與獨立 SQL 交叉覆核，響應式網頁、篩選、搜尋與 CSV 匯出。

## Windows 啟動（PowerShell）
安裝 Python 3.10+，在專案根目錄執行：

    py -3 app.py --db reconciliation.sqlite3 --port 8765

瀏覽器開啟 http://127.0.0.1:8765 。選取 data/orders.csv、data/ledger.csv，按下執行對帳匯入。應顯示 **9 筆訂單／帳本鍵、2 筆符合、7 筆異常、獨立 SQL 一致**。再次匯入應新增 0 筆，略過訂單 8 筆、帳本 13 筆。
Ctrl+C 停止伺服器。若要重新演示，改用新資料庫檔名，例如 --db demo2.sqlite3；不需刪除資料。
macOS/Linux 命令：python3 app.py --db reconciliation.sqlite3 --port 8765。

## 測試

    py -3 -m unittest discover -s tests -v
    py -3 -m pip install playwright
    py -3 -m playwright install chromium
    py -3 tests/browser_smoke.py

核心與 HTTP 測試僅需 Python 標準函式庫；瀏覽器測試才需要 Playwright/Chromium。本機 7 項單元／HTTP 測試及 Chromium 真實上傳、SQL 一致性、篩選、CSV、重複匯入、390px 手機版皆通過。GitHub Actions 定義 Windows/Linux 核心測試及 Linux Chromium 測試，遠端結果以 Actions 為準。
- [架構與規則](docs/architecture.md)
- [QA 測試矩陣](docs/qa-matrix.md)
- [面試操作](docs/interview.md)

## 限制
單一幣別、單筆付款／全額退款模型，不支援分期、正常部分退款、手續費、匯率、拒付、跨日切帳、正式會計總帳、商用權限或真實 API。多筆退款／付款在此模型需人工覆核。不提供覆寫、更正或刪除；可用另一個資料庫演示。僅綁定本機 loopback，沒有登入或部署防護，不應公開部署。
