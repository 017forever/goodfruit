# 定價助手：串接農業部「農產品交易行情」開放資料（政府資料開放授權條款）
# 欄位：交易日期、作物名稱、市場名稱、上價、中價、下價、平均價(元/公斤)、交易量(公斤)
# 日期要用民國年，例如 115.12.13
import os
from datetime import date, datetime, timedelta, timezone

import requests

from db import get_db

API_URL = os.getenv("MOA_PRICE_URL", "https://data.moa.gov.tw/Service/OpenData/FromM/FarmTransData.aspx")
CACHE_HOURS = 12

# 瑕疵程度對應的折扣係數：本站自訂的參考值，不是官方標準，可在這裡調整
DEFECT_LEVELS = {
    "light": {"label": "輕微（只有小擦痕）", "factor": 0.8},
    "medium": {"label": "中度（擦痕或大小明顯不一）", "factor": 0.65},
    "heavy": {"label": "明顯（外觀差但可食用）", "factor": 0.5},
}


def roc(d: date) -> str:
    return f"{d.year - 1911}.{d.month:02d}.{d.day:02d}"


def _to_float(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def fetch_from_api(keyword, start, end):
    """向農業部 API 抓 start～end 之間、作物名稱包含 keyword 的行情（實測：一次可查一段日期）。"""
    params = {"Crop": keyword, "StartDate": roc(start), "EndDate": roc(end), "$top": 3000}
    resp = requests.get(API_URL, params=params, timeout=20)
    resp.raise_for_status()
    rows = []
    for r in resp.json():
        name = r.get("作物名稱", "")
        price = _to_float(r.get("平均價"))
        volume = _to_float(r.get("交易量")) or 0
        if keyword in name and price:
            rows.append({"date": r.get("交易日期"), "crop": name, "market": r.get("市場名稱"),
                         "avg": price, "volume": volume})
    return rows


def last_season_window(months, today=None):
    """最近一次「已經開始的」產季：例如今天 12 月、產季 8～9 月 → 今年 8/1～9/30。"""
    today = today or date.today()
    year = today.year if today.month >= months[0] else today.year - 1
    start = date(year, months[0], 1)
    end_month = months[-1]
    end = (date(year + (end_month == 12), end_month % 12 + 1, 1) - timedelta(days=1))
    return start, min(end, today)


def fetch_both(crop):
    """一次抓兩段：近 30 天、最近一次產季。之後依品項決定用哪一段
    （例如 12 月龍眼鮮果沒有交易，但龍眼乾全年都有）。"""
    end = date.today()
    recent = fetch_from_api(crop["market_keyword"], end - timedelta(days=30), end)
    s_start, s_end = last_season_window(crop.get("season_months") or [end.month])
    season = fetch_from_api(crop["market_keyword"], s_start, s_end)
    label = f"{s_start.year} 年 {s_start.month}～{s_end.month} 月產季"
    return {"recent": recent, "season": season, "season_label": label}


def get_rows(crop):
    """先看 MongoDB 的 prices 快取，12 小時內抓過就不再呼叫 API；API 失敗時用舊快取。
    回傳 (資料 dict, 抓取時間, 來源)"""
    db = get_db()
    cache = db.prices.find_one({"crop_id": crop["id"]})
    now = datetime.now(timezone.utc)
    if cache and "data" in cache:
        fetched = cache["fetched_at"]
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=timezone.utc)
        if now - fetched < timedelta(hours=CACHE_HOURS):
            return cache["data"], fetched, "cache"
    try:
        data = fetch_both(crop)
    except Exception:
        if cache and "data" in cache:
            return cache["data"], cache["fetched_at"], "stale"
        return {"recent": [], "season": [], "season_label": ""}, None, "error"
    db.prices.replace_one({"crop_id": crop["id"]},
                          {"crop_id": crop["id"], "data": data, "fetched_at": now}, upsert=True)
    return data, now, "api"


def choose_rows(data, variant):
    """預購賣的是下一季的貨，所以一律用「最近一次產季」的行情；
    淡季零星出貨（例如 12 月的文旦）量少價低，不能代表產季行情。
    例外：全年都有交易的乾貨（品項設定 period: recent，例如龍眼乾）用近 30 天。"""
    if variant.get("period") == "recent":
        recent = filter_variant(data["recent"], variant)
        if recent:
            return recent, "近 30 天"
    return filter_variant(data["season"], variant), data["season_label"]


def pick_variant(crop, key=None):
    """同一作物在行情裡可能有不同品項，例如「龍眼-十月眼」（鮮果）和「龍眼-龍眼乾帶殼」（乾），價格差很多，要分開算。"""
    variants = crop.get("price_variants") or [{"key": "fresh", "label": crop["name"],
                                               "include": crop["market_keyword"], "exclude": []}]
    return next((v for v in variants if v["key"] == key), variants[0])


def filter_variant(rows, variant):
    """品項名稱要包含 include，且不能包含 exclude 裡任何一個字（排除加工品，例如龍眼肉、桶筍）。"""
    inc = variant.get("include", "")
    exc = variant.get("exclude") or []
    if isinstance(exc, str):
        exc = [exc] if exc else []
    return [r for r in rows if inc in r["crop"] and not any(e in r["crop"] for e in exc)]


def summarize(rows):
    """算出交易量加權的平均價，以及每天的平均價（給走勢圖用）。"""
    if not rows:
        return None
    total_volume = sum(r["volume"] for r in rows)
    if total_volume > 0:
        weighted = sum(r["avg"] * r["volume"] for r in rows) / total_volume
    else:
        weighted = sum(r["avg"] for r in rows) / len(rows)
    by_day = {}
    for r in rows:
        by_day.setdefault(r["date"], []).append(r)
    series = []
    for d in sorted(by_day):
        day_rows = by_day[d]
        vol = sum(x["volume"] for x in day_rows)
        avg = (sum(x["avg"] * x["volume"] for x in day_rows) / vol) if vol else \
            sum(x["avg"] for x in day_rows) / len(day_rows)
        series.append({"date": d, "avg": round(avg, 1), "volume": round(vol)})
    return {
        "avg": round(weighted, 1),
        "low": min(r["avg"] for r in rows),
        "high": max(r["avg"] for r in rows),
        "days": len(series),
        "markets": sorted({r["market"] for r in rows if r.get("market")}),
        "series": series,
    }


def suggest_price(avg_per_kg, unit_kg, level):
    """建議售價 = 批發平均價（近 30 天或最近產季） × 每單位公斤數 × 瑕疵折扣，取到十元。"""
    factor = DEFECT_LEVELS.get(level, DEFECT_LEVELS["medium"])["factor"]
    return int(round(avg_per_kg * unit_kg * factor / 10.0) * 10), factor
