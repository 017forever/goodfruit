# 好果不看臉：農家子女的格外品上架小幫手

颱風、乾旱讓台南的文旦、龍眼、竹筍出現擦傷或大小不一的「格外品」，品質沒問題卻賣不出去。
本網站讓農家子女幫爸媽上架格外品、誠實標示瑕疵，消費者可以篩選與預購下一季產品。
對應 SDG 12.3（減少糧食損失）與 SDG 13（氣候行動）。

- 線上網址：https://goodfruit.onrender.com
- GitHub：https://github.com/017forever/goodfruit
- 技術：Flask、MongoDB（本機 / Atlas）、Jinja2、Bootstrap 5、JavaScript、Chart.js、農業部開放資料 API、Groq LLM、Render

## 功能

| 頁面 | 網址 | 說明 |
| --- | --- | --- |
| 首頁 | `/` | 格外品說明、三種作物入口、最新上架 |
| 作物頁 | `/crop/<id>` | 產區、產季、批發行情走勢、可上架的格外品、挑選保存、營養與注意事項、延伸閱讀出處 |
| 商品列表 | `/products` | 依作物即時篩選（JavaScript） |
| 預購 | `/order/<id>` | 填姓名、聯絡方式、數量，送出後扣庫存，庫存不足會擋下 |
| 賣家註冊登入 | `/seller/register`、`/seller/login` | 農家子女用帳號（可用 Email）註冊，填農場名稱與所在地；密碼以 werkzeug 雜湊後存進 MongoDB `sellers`，登入狀態存在 Flask session；消費者不需註冊 |
| 上架管理 | `/seller` | 只能新增、編輯、刪除**自己的**商品，並查看自己商品收到的預購訂單；要勾選「非落果、無腐爛」才能上架 |
| AI 商品介紹 | 上架表單按鈕 | Groq 依作物資料與瑕疵說明寫介紹，規定要誠實寫出瑕疵 |
| 定價助手 | 上架表單按鈕、作物頁 | 串接農業部「農產品交易行情」API，最近一次產季（依 crops.json 的 season_months；全年有交易的龍眼乾用近 30 天，並排除龍眼肉、桶筍等加工品）交易量加權平均價 × 每單位公斤 × 瑕疵折扣＝建議售價；非產季時另外顯示「近 30 天參考價」但不拿來定價；結果快取在 MongoDB 12 小時，作物頁畫出走勢圖 |
| AI 小幫手 | 每頁右下角 | 聊天泡泡，後端 `/api/ai/chat` 把網站介紹、三種作物資料、營養、目前行情與上架中商品一起交給 Groq，規定只能根據這些資料用繁體中文回答；每個瀏覽器每小時最多 20 題 |
| 使用說明 | `/guide` | 農家上架步驟、消費者預購步驟、上架規則 |
| 惜食成果儀表板 | `/impact` | 用 MongoDB aggregate 統計各作物預購救回的公斤數，Chart.js 畫長條圖 |
| 關於 | `/about` | 所有資料來源 |

## 專案結構

```
goodfruit/
├─ app.py              # 路由與頁面邏輯
├─ db.py               # MongoDB 連線
├─ ai.py               # Groq 商品介紹、AI 小幫手
├─ prices.py           # 農業部交易行情、快取、建議售價
├─ seed.py             # 匯入作物資料
├─ demo_data.py        # 放入／清除展示用範例資料
├─ verify_prices.py    # 核對定價助手的計算
├─ check_db.py         # 查看資料庫的行情快取
├─ data/crops.json     # 三種作物內容與出處
├─ templates/          # Jinja2 模板
├─ static/css, js/     # 樣式、篩選與 AI 按鈕的 JavaScript
├─ pyproject.toml      # uv 用
└─ requirements.txt    # Render 用
```

## 在自己電腦執行（Windows PowerShell）

1. 先安裝並開啟 MongoDB Community（ch6）。
2. 在專案資料夾執行：
   ```
   uv sync
   copy .env.example .env      # 打開 .env 填入 GROQ_API_KEY 等設定
   uv run python seed.py       # 匯入三種作物
   uv run python demo_data.py  # （選用）放入範例農場、商品、訂單
   uv run python app.py
   ```
3. 瀏覽器打開 http://localhost:5000

## 範例資料

`demo_data.py` 會建立 3 個範例農場、6 個商品、6 筆預購訂單，全部標記 `demo: True`，商品卡會顯示「範例」，惜食成果頁也會註明含範例訂單。

| 帳號 | 農場 | 密碼 |
| --- | --- | --- |
| demo-pomelo | 黃家文旦園（麻豆區） | demo1234 |
| demo-longan | 陳家龍眼園（東山區） | demo1234 |
| demo-bamboo | 李家竹筍園（關廟區） | demo1234 |

重複執行會先清掉舊的範例資料再放一次；`uv run python demo_data.py --clear` 只清除範例資料，不會動到真正註冊的帳號與商品。

## 部署到 Render（ch5、ch6）

1. 在 MongoDB Atlas 建免費叢集，取得連線字串；Network Access 加入 `0.0.0.0/0`。
2. 把專案上傳 GitHub（`.env` 不要上傳，`.gitignore` 已排除）。
3. Render → New → Web Service → 連到 GitHub repo，設定：
   - Build Command：`pip install -r requirements.txt`
   - Start Command：`gunicorn app:app --timeout 120`（AI 小幫手第一次要抓行情，預設 30 秒可能不夠）
   - Environment Variables：`MONGO_URI`（Atlas 字串）、`GROQ_API_KEY`、`MONGO_DB=goodfruit`、`GROQ_MODEL`、`GROQ_CHAT_MODEL`、`SECRET_KEY`（登入 session 會用它簽章，務必設定一串隨機文字）、`PYTHON_VERSION=3.12.6`
4. 部署完成後，在自己電腦把 `.env` 的 `MONGO_URI` 改成 Atlas 字串，執行一次 `uv run python seed.py`，作物資料就會進到雲端資料庫。

注意：Render 免費方案 15 分鐘沒有流量會休眠，demo 前先打開網址叫醒它。
Groq 的可用模型會變動，若出錯請到 Groq Console 查看模型清單，改 `GROQ_MODEL`（商品介紹）或 `GROQ_CHAT_MODEL`（AI 小幫手）。

## 資料來源

作物內容的每一條出處都在 `data/crops.json` 的 `sources`，網站的「關於與資料來源」頁會全部列出。

## 定價助手要先測試的事

農業部 API 網址與參數（`Crop`、民國年 `StartDate`／`EndDate`）寫在 `prices.py`。
已實測：`Crop=文旦&StartDate=114.08.15&EndDate=114.09.30` 可一次查一段日期，作物名稱為「柚子-文旦」。
請在自己電腦打開 `http://localhost:5000/api/price/pomelo?kg=6&level=medium`，確認有回傳價格。
如果抓不到：
1. 到農業部資料開放平臺確認「農產品交易行情」的最新網址，填到 `.env` 的 `MOA_PRICE_URL`。
2. 確認行情裡的作物名稱包含 `data/crops.json` 的 `market_keyword`（文旦、龍眼、綠竹筍），不同就改關鍵字。
抓不到時網站不會壞，只會顯示「目前抓不到行情，可以先自行定價」。

瑕疵折扣（輕微 0.8、中度 0.65、明顯 0.5）是本站自訂的參考值，可在 `prices.py` 的 `DEFECT_LEVELS` 調整。
