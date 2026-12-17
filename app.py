# 好果不看臉：農家子女的格外品上架小幫手
# Flask 主程式（ch4 路由、GET/POST、Jinja2；ch6 PyMongo CRUD；ch7 AI）
import os
from datetime import datetime, timedelta, timezone
from functools import wraps

from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
import re

from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from pymongo import ReturnDocument
from werkzeug.security import check_password_hash, generate_password_hash

from ai import AIError, chat, generate_description
from prices import (DEFECT_LEVELS, choose_rows, filter_variant, get_rows, pick_variant,
                    suggest_price, summarize)
from db import get_db

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-change-me")


# ---------- 小工具 ----------
def to_object_id(pid):
    try:
        return ObjectId(pid)
    except (InvalidId, TypeError):
        abort(404)


def all_crops():
    return list(get_db().crops.find({}, {"_id": 0}))


def get_crop(crop_id):
    crop = get_db().crops.find_one({"id": crop_id}, {"_id": 0})
    if crop is None:
        abort(404)
    return crop


# 賣家（農家子女）註冊時可選的所在地
LOCATIONS = ["台南市麻豆區", "台南市東山區", "台南市關廟區", "台南市其他區"]
ACCOUNT_RE = re.compile(r"^[A-Za-z0-9._@+-]{3,40}$")


def seller_required(view):
    """上架管理頁要先登入：session 裡沒有 seller_id 就導到登入頁（ch5 session）。"""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("seller_id"):
            if request.path.startswith("/api/"):
                return jsonify(error="請先登入。"), 401
            flash("請先登入或註冊，才能上架商品。")
            return redirect(url_for("seller_login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def own_product(pid):
    """取出商品，並確認是目前登入的賣家上架的；不是自己的就當作找不到（404）。"""
    product = get_db().products.find_one({"_id": to_object_id(pid), "seller_id": session["seller_id"]})
    if product is None:
        abort(404)
    return product


def safe_next(url):
    """登入後要跳回的網址只接受站內路徑，避免被導到外部網站。"""
    return url if url and url.startswith("/") and not url.startswith("//") else url_for("seller")


def read_product_form(form):
    """讀取並檢查上架表單，回傳 (資料, 錯誤清單)。"""
    errors = []
    crop = get_db().crops.find_one({"id": form.get("crop_id")})
    if crop is None:
        errors.append("請選擇作物。")
    title = form.get("title", "").strip()
    if not title:
        errors.append("請填寫商品名稱。")
    try:
        price = int(form.get("price", ""))
        if price <= 0:
            raise ValueError
    except ValueError:
        price = 0
        errors.append("價格請填正整數。")
    try:
        stock = int(form.get("stock", ""))
        if stock < 0:
            raise ValueError
    except ValueError:
        stock = 0
        errors.append("數量請填 0 以上的整數。")
    try:
        unit_kg = float(form.get("unit_kg", ""))
        if unit_kg <= 0:
            raise ValueError
    except ValueError:
        unit_kg = 0
        errors.append("每單位重量請填大於 0 的數字（公斤）。")
    defect_level = form.get("defect_level", "medium")
    if defect_level not in DEFECT_LEVELS:
        defect_level = "medium"
    if form.get("safe_checked") != "on":
        errors.append("請確認商品不是落果、沒有腐爛，才能上架。")
    data = {
        "crop_id": form.get("crop_id"),
        "district": crop["district"] if crop else "",
        "title": title,
        "defect_type": form.get("defect_type", "").strip(),
        "note": form.get("note", "").strip(),
        "description": form.get("description", "").strip(),
        "unit": form.get("unit", "").strip() or "箱",
        "price": price,
        "stock": stock,
        "unit_kg": unit_kg,
        "defect_level": defect_level,
        "price_variant": form.get("price_variant", "fresh"),
        "ship_month": form.get("ship_month", "").strip(),
        "safe_checked": form.get("safe_checked") == "on",
    }
    return data, errors


@app.template_filter("tw_time")
def tw_time(dt):
    """資料庫存的是國際標準時間（UTC），顯示時轉成台灣時間（UTC+8）。"""
    if not dt:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")


ASSET_VERSION = "20261217"  # 改了 CSS／JS 就換這個數字，瀏覽器會重新下載


@app.context_processor
def inject_asset_version():
    return {"asset_version": ASSET_VERSION}


@app.context_processor
def inject_crops():
    # 讓每個模板都能用 crop_map 把 crop_id 轉成作物名稱
    return {"crop_map": {c["id"]: c for c in all_crops()}}


# ---------- 前台頁面 ----------
@app.route("/")
def index():
    db = get_db()
    latest = list(db.products.find({"stock": {"$gt": 0}}).sort("created_at", -1).limit(3))
    agg = list(db.orders.aggregate([{"$group": {"_id": None, "kg": {"$sum": "$kg"}, "orders": {"$sum": 1}}}]))
    saved = {"kg": round(agg[0]["kg"], 1) if agg else 0, "orders": agg[0]["orders"] if agg else 0,
             "products": db.products.count_documents({})}
    return render_template("index.html", crops=all_crops(), latest=latest, saved=saved)


@app.route("/crop/<crop_id>")
def crop_page(crop_id):
    crop = get_crop(crop_id)
    products = list(get_db().products.find({"crop_id": crop_id}).sort("created_at", -1))
    return render_template("crop.html", crop=crop, products=products)


@app.route("/products")
def products():
    items = list(get_db().products.find().sort("created_at", -1))
    return render_template("products.html", products=items, crops=all_crops(),
                           selected=request.args.get("crop", ""))


@app.route("/order/<pid>", methods=["GET", "POST"])
def order(pid):
    db = get_db()
    product = db.products.find_one({"_id": to_object_id(pid)})
    if product is None:
        abort(404)
    errors = []
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        contact = request.form.get("contact", "").strip()
        try:
            qty = int(request.form.get("qty", ""))
            if qty <= 0:
                raise ValueError
        except ValueError:
            qty = 0
            errors.append("數量請填正整數。")
        if not name or not contact:
            errors.append("請填寫姓名與聯絡方式。")
        if not errors:
            # 只有庫存足夠時才扣庫存；一個指令完成，避免兩人同時下單時超賣
            updated = db.products.find_one_and_update(
                {"_id": product["_id"], "stock": {"$gte": qty}},
                {"$inc": {"stock": -qty}},
                return_document=ReturnDocument.AFTER,
            )
            if updated is None:
                errors.append(f"庫存不足，目前剩 {product['stock']} {product['unit']}。")
            else:
                db.orders.insert_one({
                    "product_id": product["_id"], "crop_id": product["crop_id"],
                    "seller_id": product.get("seller_id"), "product_title": product["title"],
                    "name": name, "contact": contact, "qty": qty,
                    # 記下這筆救回幾公斤，給惜食成果儀表板統計
                    "kg": round(qty * float(product.get("unit_kg") or 0), 2),
                    "created_at": datetime.now(timezone.utc),
                })
                return render_template("order_done.html", product=updated, qty=qty, name=name)
    return render_template("order.html", product=product, errors=errors, form=request.form)


@app.route("/impact")
def impact():
    """惜食成果儀表板：用 MongoDB aggregate 依作物統計預購救回的公斤數。"""
    db = get_db()
    per_crop = {r["_id"]: r for r in db.orders.aggregate([
        {"$group": {"_id": "$crop_id", "kg": {"$sum": "$kg"}, "orders": {"$sum": 1}}}
    ])}
    listed = {r["_id"]: r for r in db.products.aggregate([
        {"$group": {"_id": "$crop_id", "count": {"$sum": 1}}}
    ])}
    rows = []
    for c in all_crops():
        rows.append({"id": c["id"], "name": c["name"], "district": c["district"],
                     "kg": round(per_crop.get(c["id"], {}).get("kg", 0), 1),
                     "orders": per_crop.get(c["id"], {}).get("orders", 0),
                     "products": listed.get(c["id"], {}).get("count", 0)})
    totals = {"kg": round(sum(r["kg"] for r in rows), 1),
              "orders": sum(r["orders"] for r in rows),
              "products": sum(r["products"] for r in rows)}
    has_demo = db.orders.count_documents({"demo": True}) > 0
    return render_template("impact.html", rows=rows, totals=totals, has_demo=has_demo)


@app.route("/api/price/<crop_id>")
def api_price(crop_id):
    """定價助手 API：回傳批發行情摘要（一律用最近一次產季；全年有交易的乾貨用近 30 天），帶 kg 和 level 時一併算建議售價。"""
    crop = get_crop(crop_id)
    data_all, fetched_at, source = get_rows(crop)
    variant = pick_variant(crop, request.args.get("variant"))
    rows, period = choose_rows(data_all, variant)
    summary = summarize(rows)
    if summary is None:
        return jsonify(error="目前抓不到這個作物的批發行情，可以先自行定價。", source=source), 503
    data = {"crop": variant["label"], "variant": variant["key"], "source": source, "period": period,
            "fetched_at": fetched_at.isoformat() if fetched_at else None, **summary}
    # 近期行情只當參考：淡季貨少、價格常比產季高，不拿來算建議售價
    if period != "近 30 天":
        recent = summarize(filter_variant(data_all.get("recent", []), variant))
        if recent:
            data["recent"] = {"avg": recent["avg"], "low": recent["low"], "high": recent["high"],
                              "days": recent["days"]}
    try:
        kg = float(request.args.get("kg", ""))
    except ValueError:
        kg = 0
    if kg > 0:
        level = request.args.get("level", "medium")
        price, factor = suggest_price(summary["avg"], kg, level)
        data["suggestion"] = {"price": price, "factor": factor, "kg": kg,
                              "level_label": DEFECT_LEVELS.get(level, DEFECT_LEVELS["medium"])["label"]}
    return jsonify(data)


@app.route("/guide")
def guide():
    return render_template("guide.html")


@app.route("/about")
def about():
    return render_template("about.html", crops=all_crops())


# ---------- 上架管理（農家子女） ----------
@app.route("/seller/register", methods=["GET", "POST"])
def seller_register():
    """賣家註冊：帳號（可用 Email）、密碼、農場名稱、所在地。密碼加密後才存進資料庫。"""
    db = get_db()
    errors, form = [], request.form
    if request.method == "POST":
        account = form.get("account", "").strip().lower()
        password = form.get("password", "")
        farm_name = form.get("farm_name", "").strip()
        location = form.get("location", "")
        if not ACCOUNT_RE.match(account):
            errors.append("帳號請用 3～40 個英文、數字或 Email（可包含 . _ @ + -）。")
        elif db.sellers.find_one({"account": account}):
            errors.append("這個帳號已經有人使用，請換一個。")
        if len(password) < 6:
            errors.append("密碼至少 6 個字元。")
        elif password != form.get("password2", ""):
            errors.append("兩次輸入的密碼不一樣。")
        if not farm_name:
            errors.append("請填寫農場名稱。")
        if location not in LOCATIONS:
            errors.append("請選擇所在地。")
        if not errors:
            result = db.sellers.insert_one({
                "account": account, "password_hash": generate_password_hash(password),
                "farm_name": farm_name, "location": location,
                "created_at": datetime.now(timezone.utc),
            })
            session["seller_id"] = str(result.inserted_id)
            session["farm_name"] = farm_name
            flash(f"註冊成功，歡迎 {farm_name}！")
            return redirect(url_for("seller"))
    return render_template("seller_register.html", errors=errors, form=form, locations=LOCATIONS)


@app.route("/seller/login", methods=["GET", "POST"])
def seller_login():
    if request.method == "POST":
        account = request.form.get("account", "").strip().lower()
        user = get_db().sellers.find_one({"account": account})
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session["seller_id"] = str(user["_id"])
            session["farm_name"] = user["farm_name"]
            return redirect(safe_next(request.args.get("next")))
        flash("帳號或密碼錯誤。")
    return render_template("seller_login.html")


@app.route("/seller/logout")
def seller_logout():
    session.pop("seller_id", None)
    session.pop("farm_name", None)
    flash("已登出。")
    return redirect(url_for("index"))


@app.route("/seller")
@seller_required
def seller():
    """賣家後台：只列出自己的商品，以及消費者對自己商品下的訂單。"""
    db = get_db()
    me = session["seller_id"]
    items = list(db.products.find({"seller_id": me}).sort("created_at", -1))
    orders = list(db.orders.find({"seller_id": me}).sort("created_at", -1))
    return render_template("seller.html", products=items, orders=orders)


@app.route("/seller/new", methods=["GET", "POST"])
@seller_required
def product_new():
    errors, data = [], {}
    if request.method == "POST":
        data, errors = read_product_form(request.form)
        if not errors:
            data["created_at"] = datetime.now(timezone.utc)
            data["seller_id"] = session["seller_id"]
            data["farm_name"] = session["farm_name"]
            get_db().products.insert_one(data)
            flash("上架成功！")
            return redirect(url_for("seller"))
    return render_template("product_form.html", product=data, errors=errors,
                           crops=all_crops(), mode="new", levels=DEFECT_LEVELS)


@app.route("/seller/<pid>/edit", methods=["GET", "POST"])
@seller_required
def product_edit(pid):
    db = get_db()
    product = own_product(pid)
    oid = product["_id"]
    errors = []
    if request.method == "POST":
        data, errors = read_product_form(request.form)
        if not errors:
            data["farm_name"] = session["farm_name"]
            db.products.update_one({"_id": oid, "seller_id": session["seller_id"]}, {"$set": data})
            flash("已更新商品。")
            return redirect(url_for("seller"))
        product = {**data, "_id": oid}
    return render_template("product_form.html", product=product, errors=errors,
                           crops=all_crops(), mode="edit", levels=DEFECT_LEVELS)


@app.route("/seller/<pid>/delete", methods=["POST"])
@seller_required
def product_delete(pid):
    product = own_product(pid)
    get_db().products.delete_one({"_id": product["_id"], "seller_id": session["seller_id"]})
    flash("已刪除商品。")
    return redirect(url_for("seller"))


@app.route("/api/ai/description", methods=["POST"])
@seller_required
def ai_description():
    body = request.get_json(silent=True) or {}
    crop = get_db().crops.find_one({"id": body.get("crop_id")}, {"_id": 0})
    if crop is None:
        return jsonify(error="請先選擇作物。"), 400
    try:
        text = generate_description(crop, body.get("title", ""), body.get("defect_type", ""), body.get("note", ""))
    except AIError as e:
        return jsonify(error=str(e)), 503
    return jsonify(text=text)


# ---------- AI 小幫手 ----------
SITE_INTRO = """網站名稱：好果不看臉：農家子女的格外品上架小幫手（台南格外品惜食平台），動態網頁設計期末專題，團隊「果然農藝」。
在做什麼：台南農家常有外觀有瑕疵、但能正常食用的「格外品」（例如果皮風斑、形狀不端正、大小不在分級範圍），因為賣相不好被低價收購或丟棄。本站讓農家子女幫爸媽把格外品上架，消費者用預購方式購買下一季的收成，減少食物浪費（對應 SDG 12.3 減少糧食損失、SDG 13 氣候行動）。
作物與產區：台南麻豆區文旦柚、東山區龍眼、關廟區綠竹筍。
重要規則：落果、腐爛、未成熟的作物不能上架；上架時必須誠實寫出瑕疵。
農家怎麼上架：按右上角「我要上架」註冊（帳號可用 Email，填農場名稱與所在地）→ 登入後按「上架新商品」→ 選作物、填瑕疵、重量與數量 → 可按「依農業部批發行情算建議售價」由定價助手參考農業部批發行情計算 → 可按「用 AI 產生介紹」產生商品介紹 → 勾選「非落果、無腐爛」後送出。後台可以查看自己商品收到的預購訂單。
消費者怎麼預購：到「所有商品」或作物頁挑選 → 按「預購」→ 填姓名、聯絡方式與數量即可，不需要註冊。
定價助手：取農業部「農產品交易行情」最近一次產季的交易量加權批發平均價 × 每單位公斤數 × 瑕疵折扣（輕微 0.8、中度 0.65、明顯 0.5，本站自訂的參考值），排除龍眼肉、桶筍等加工品；龍眼乾全年有交易，用近 30 天。
惜食成果：「惜食成果」頁統計預購救回了多少公斤的格外品。
頁面：首頁、文旦柚／龍眼／綠竹筍作物頁、所有商品、惜食成果、使用說明、關於。"""


def price_line(crop):
    """把每個作物的行情整理成一行文字給 AI 參考；抓不到就寫抓不到。"""
    try:
        data_all, _, _ = get_rows(crop)
    except Exception:
        return "批發行情：目前抓不到資料。"
    parts = []
    for v in crop.get("price_variants") or [pick_variant(crop)]:
        rows, period = choose_rows(data_all, v)
        s = summarize(rows)
        if s:
            line = f"{v['label']}：{period}交易量加權平均批發價 {s['avg']} 元/公斤（區間 {s['low']}～{s['high']}）"
            if period != "近 30 天":
                r = summarize(filter_variant(data_all.get("recent", []), v))
                if r:
                    line += f"；近 30 天參考價 {r['avg']} 元/公斤（非產季，貨少價高）"
            parts.append(line)
    return "批發行情：" + ("；".join(parts) if parts else "目前抓不到資料。")


def chat_context():
    lines = [SITE_INTRO, ""]
    for c in all_crops():
        n = c.get("nutrition") or {}
        lines += [
            f"【{c['name']}】產區：台南市{c['district']}；產季：{c['season']}",
            f"介紹：{c['intro']}",
            f"氣候影響：{c.get('climate', '')}",
            f"可上架的格外品：{'、'.join(c.get('defects', []))}；不可上架：{'、'.join(c.get('not_allowed', []))}",
            f"挑選與保存：{' '.join(c.get('tips', []))}",
            f"營養（每 100 公克）：{n.get('per100g', '無資料')}",
            f"好處：{' '.join(n.get('benefits', []))}",
            f"注意：{' '.join(n.get('cautions', []))}",
            price_line(c),
            "",
        ]
    items = list(get_db().products.find({"stock": {"$gt": 0}}).sort("created_at", -1).limit(10))
    if items:
        lines.append("目前上架中的商品：")
        for p in items:
            lines.append(f"- {p['title']}（{p.get('farm_name', '')}）NT$ {p['price']}/{p['unit']}，"
                         f"瑕疵：{p.get('defect_type') or '未填'}，剩 {p['stock']} {p['unit']}")
    else:
        lines.append("目前上架中的商品：無")
    return "\n".join(lines)


CHAT_LIMIT = 20  # 每個瀏覽器每小時最多問幾題，避免用光 Groq 免費額度


@app.route("/api/ai/chat", methods=["POST"])
def ai_chat():
    body = request.get_json(silent=True) or {}
    message = str(body.get("message", "")).strip()
    if not message:
        return jsonify(error="請輸入問題。"), 400
    if len(message) > 300:
        return jsonify(error="問題請在 300 字以內。"), 400
    # 用 session 記錄最近一小時發問的時間，超過上限就先擋下
    now = datetime.now(timezone.utc).timestamp()
    recent = [t for t in session.get("chat_times", []) if now - t < 3600]
    if len(recent) >= CHAT_LIMIT:
        return jsonify(error="發問次數有點多了，請一小時後再試。"), 429
    session["chat_times"] = recent + [now]
    history = []
    for h in (body.get("history") or [])[-6:]:  # 只帶最近 3 輪對話，節省額度
        if isinstance(h, dict) and h.get("role") in ("user", "assistant"):
            history.append({"role": h["role"], "content": str(h.get("content", ""))[:600]})
    try:
        answer = chat(chat_context(), history, message)
    except AIError as e:
        return jsonify(error=str(e)), 503
    return jsonify(answer=answer)


@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=os.getenv("FLASK_DEBUG") == "1")
