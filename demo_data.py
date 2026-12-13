# 放入展示用的範例資料：3 個範例農場、6 個商品、幾筆預購訂單
# 用法：uv run python demo_data.py          放入（重複執行會先清掉舊的範例資料再放一次）
#       uv run python demo_data.py --clear  只清除範例資料
# 所有範例資料都有 demo: True 標記，不會動到真正註冊的帳號與商品。
import sys
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

load_dotenv()

from werkzeug.security import generate_password_hash  # noqa: E402

from db import get_db  # noqa: E402

DEMO_PASSWORD = "demo1234"

SELLERS = [
    {"account": "demo-pomelo", "farm_name": "黃家文旦園", "location": "台南市麻豆區"},
    {"account": "demo-longan", "farm_name": "陳家龍眼園", "location": "台南市東山區"},
    {"account": "demo-bamboo", "farm_name": "李家竹筍園", "location": "台南市關廟區"},
]

# (賣家帳號, 商品資料)
PRODUCTS = [
    ("demo-pomelo", dict(
        crop_id="pomelo", district="麻豆區", title="麻豆老欉文旦 風斑格外品",
        defect_type="果皮風斑擦痕", defect_level="light", unit="箱", unit_kg=6, price=120, stock=20,
        ship_month="2027 年 8 月下旬", price_variant="fresh",
        note="颱風季樹枝摩擦留下的擦痕，只在果皮表面。",
        description="果皮上有颱風季留下的風斑擦痕，只影響外觀，剝開後果肉一樣細緻、酸甜多汁。"
                    "老欉文旦產量少，格外品價格比一般分級品親民，適合自己吃或切盤分享。")),
    ("demo-pomelo", dict(
        crop_id="pomelo", district="麻豆區", title="麻豆文旦 小果（重量未達分級）",
        defect_type="重量不在分級範圍內", defect_level="medium", unit="箱", unit_kg=5, price=90, stock=15,
        ship_month="2027 年 8 月下旬", price_variant="fresh",
        note="單顆約 350 公克，比一般規格小。",
        description="單顆比一般分級規格小一點，所以進不了禮盒。小果果肉相對細緻、比較耐放，"
                    "一個人或小家庭吃剛好，一箱可以慢慢吃。")),
    ("demo-longan", dict(
        crop_id="longan", district="東山區", title="東山龍眼 大小不一",
        defect_type="果粒大小不均", defect_level="medium", unit="箱", unit_kg=3, price=100, stock=25,
        ship_month="2027 年 8 月", price_variant="fresh",
        note="同一串果粒大小差很多，不好分級。",
        description="同一串上的果粒有大有小，排不進整齊的禮盒，但甜度和香氣沒有差別。"
                    "新鮮龍眼請冷藏，盡早吃完。")),
    ("demo-longan", dict(
        crop_id="longan", district="東山區", title="東山柴燒龍眼乾 果粒不均",
        defect_type="果粒大小與烘焙色澤不均", defect_level="light", unit="包", unit_kg=0.6, price=70, stock=30,
        ship_month="現貨，下單後一週內出貨", price_variant="dried",
        note="傳統土窯柴燒，顆粒大小和顏色不一致。",
        description="用傳統土窯柴燒，果粒大小和烘焙顏色不太一致，所以列為格外品。"
                    "帶殼保存，煮甜湯或泡茶都很香，糖分較高請適量食用。")),
    ("demo-bamboo", dict(
        crop_id="bamboo", district="關廟區", title="關廟綠竹筍 彎曲格外品",
        defect_type="彎曲度不符分級", defect_level="medium", unit="箱", unit_kg=3, price=260, stock=10,
        ship_month="2027 年 5 月", price_variant="fresh",
        note="筍身彎得比較厲害，不符合分級標準。",
        description="筍身彎得比較明顯，不符合市場分級，但切開一樣潔白細嫩。"
                    "採收當天出貨，收到後請盡快煮熟再冷藏，涼拌或煮湯都適合。")),
    ("demo-bamboo", dict(
        crop_id="bamboo", district="關廟區", title="關廟綠竹筍 外殼擦傷",
        defect_type="筍殼擦傷", defect_level="light", unit="箱", unit_kg=2, price=210, stock=8,
        ship_month="2027 年 5 月", price_variant="fresh",
        note="採收搬運時筍殼擦傷，筍肉沒有影響。",
        description="採收時筍殼有擦傷，剝掉外殼後筍肉完全沒有影響。份量 2 公斤，小家庭剛好。")),
]

# (商品名稱, 訂購人, 聯絡方式, 數量, 幾天前下單)
ORDERS = [
    ("麻豆老欉文旦 風斑格外品", "王小姐", "0912-000-001", 3, 6),
    ("麻豆文旦 小果（重量未達分級）", "張先生", "demo.chang@example.com", 2, 5),
    ("東山龍眼 大小不一", "劉小姐", "0912-000-003", 4, 4),
    ("東山柴燒龍眼乾 果粒不均", "吳先生", "0912-000-004", 5, 3),
    ("關廟綠竹筍 彎曲格外品", "蔡小姐", "0912-000-005", 2, 2),
    ("麻豆老欉文旦 風斑格外品", "許同學", "demo.hsu@example.com", 1, 1),
]


def clear(db):
    n = db.orders.delete_many({"demo": True}).deleted_count
    p = db.products.delete_many({"demo": True}).deleted_count
    s = db.sellers.delete_many({"demo": True}).deleted_count
    print(f"已清除範例資料：農場 {s} 個、商品 {p} 個、訂單 {n} 筆")


def load(db):
    clear(db)
    now = datetime.now(timezone.utc)
    seller_ids = {}
    for s in SELLERS:
        r = db.sellers.insert_one({**s, "password_hash": generate_password_hash(DEMO_PASSWORD),
                                   "created_at": now - timedelta(days=10), "demo": True})
        seller_ids[s["account"]] = (str(r.inserted_id), s["farm_name"])

    products = {}
    for i, (account, data) in enumerate(PRODUCTS):
        sid, farm = seller_ids[account]
        doc = {**data, "seller_id": sid, "farm_name": farm, "safe_checked": True,
               "created_at": now - timedelta(days=9, minutes=i), "demo": True}
        doc["_id"] = db.products.insert_one(doc).inserted_id
        products[doc["title"]] = doc

    for title, name, contact, qty, days in ORDERS:
        p = products[title]
        db.orders.insert_one({
            "product_id": p["_id"], "crop_id": p["crop_id"], "seller_id": p["seller_id"],
            "product_title": title, "name": name, "contact": contact, "qty": qty,
            "kg": round(qty * p["unit_kg"], 2), "created_at": now - timedelta(days=days), "demo": True,
        })
        db.products.update_one({"_id": p["_id"]}, {"$inc": {"stock": -qty}})

    print(f"已放入範例資料：農場 {len(SELLERS)} 個、商品 {len(PRODUCTS)} 個、訂單 {len(ORDERS)} 筆")
    print(f"範例帳號：{'、'.join(s['account'] for s in SELLERS)}，密碼都是 {DEMO_PASSWORD}")


if __name__ == "__main__":
    database = get_db()
    if "--clear" in sys.argv:
        clear(database)
    else:
        load(database)
