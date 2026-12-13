# 查看 MongoDB 的 prices 快取裡存了什麼（不用開 Compass）
# 用法：uv run python check_db.py
from dotenv import load_dotenv

load_dotenv()

from db import get_db  # noqa: E402

docs = list(get_db().prices.find())
if not docs:
    print("prices 還是空的：請先開一次作物頁，或先跑 verify_prices.py，網站才會去抓資料並存起來。")

for d in docs:
    data = d.get("data", {})
    recent, season = data.get("recent", []), data.get("season", [])
    print("=" * 60)
    print(f"作物：{d['crop_id']}　抓取時間：{d.get('fetched_at')}")
    print(f"  近 30 天：{len(recent)} 筆　{data.get('season_label', '產季')}：{len(season)} 筆")
    sample = (recent or season)[:3]
    for r in sample:
        print(f"  範例 → {r['date']}｜{r['crop']}｜{r['market']}｜平均價 {r['avg']}｜交易量 {r['volume']}")
