# 資料庫連線（ch6）
# 用 ch2 學過的「單例」概念：整個程式只建立一次 MongoClient，之後重複使用。
import os
from pymongo import MongoClient

_client = None


def get_db():
    global _client
    if _client is None:
        # 本機開發用 localhost；部署到 Render 時改讀 .env / 環境變數的 MONGO_URI（Atlas 連線字串）
        uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
        _client = MongoClient(uri)
    return _client[os.getenv("MONGO_DB", "goodfruit")]
