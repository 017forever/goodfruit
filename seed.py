# 匯入三種作物資料到 MongoDB（12/10 要做的事）
# 執行：uv run python seed.py
import json
from pathlib import Path

from dotenv import load_dotenv

from db import get_db

load_dotenv()


def seed():
    db = get_db()
    crops = json.loads(Path(__file__).with_name("data").joinpath("crops.json").read_text(encoding="utf-8"))
    for crop in crops:
        # upsert：有就更新、沒有就新增，所以重複執行也不會產生重複資料
        db.crops.replace_one({"id": crop["id"]}, crop, upsert=True)
    print(f"已匯入 {len(crops)} 種作物")


if __name__ == "__main__":
    seed()
