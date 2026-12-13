# 核對定價助手：自己向農業部抓原始資料、自己算一次平均價，再跟網站 /api/price 的結果比對
# 先在一個終端機執行 uv run python app.py，再開另一個終端機執行：uv run python verify_prices.py
from datetime import date, timedelta

import requests

from prices import API_URL, last_season_window, roc

SITE = "http://localhost:5000"
CHECKS = [
    # (作物 id, 查詢關鍵字, 產季月份, 品項要包含, 品項要排除, 用近 30 天?, variant)
    ("pomelo", "文旦", [8, 9], "文旦", [], False, "fresh"),
    ("longan", "龍眼", [8, 9], "龍眼", ["乾", "肉"], False, "fresh"),
    ("longan", "龍眼", [8, 9], "龍眼乾", [], True, "dried"),
    ("bamboo", "綠竹筍", [4, 5, 6, 7], "綠竹筍", ["桶筍"], False, "fresh"),
]


def fetch(keyword, start, end, inc, exc):
    raw = requests.get(API_URL, params={"Crop": keyword, "StartDate": roc(start),
                                        "EndDate": roc(end), "$top": 3000}, timeout=20).json()
    return [r for r in raw if inc in r["作物名稱"] and not any(e in r["作物名稱"] for e in exc)]


for crop_id, keyword, months, inc, exc, use_recent, variant in CHECKS:
    print("=" * 60)
    today = date.today()
    rows = fetch(keyword, today - timedelta(days=30), today, inc, exc) if use_recent else []
    period = "近 30 天"
    if not rows:  # 跟網站同樣的規則：一律用最近一次產季（龍眼乾除外）
        start, end = last_season_window(months)
        rows = fetch(keyword, start, end, inc, exc)
        period = f"{start.year} 年 {start.month}～{end.month} 月產季"
    vol = sum(r["交易量"] for r in rows)
    my_avg = round(sum(r["平均價"] * r["交易量"] for r in rows) / vol, 1) if vol else None
    print(f"{crop_id} / {variant}（{period}）：符合品項 {len(rows)} 筆")
    print("  品項名稱：", sorted({r["作物名稱"] for r in rows}))
    print("  自己算的交易量加權平均價：", my_avg, "元/公斤")

    site = requests.get(f"{SITE}/api/price/{crop_id}", params={"variant": variant}, timeout=60).json()
    print("  網站 API 回傳：", site.get("avg"), "元/公斤，期間：", site.get("period"), "，來源：", site.get("source"))
    if my_avg is not None and site.get("avg") is not None:
        print("  結果：", "✅ 一致" if abs(my_avg - site["avg"]) <= 0.1 else "❌ 不一致，請截圖給 Claude")
