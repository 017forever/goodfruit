# 測試農業部「農產品交易行情」API 抓不抓得到資料
# 執行：uv run python test_price_api.py
# 把畫面上印出來的結果整段複製給 Claude
import requests

URL = "https://data.moa.gov.tw/Service/OpenData/FromM/FarmTransData.aspx"

tests = [
    ("香蕉（現在是產季，用來確認 API 本身能用）", "香蕉", "115.12.01", "115.12.12"),
    ("文旦：去年產季", "文旦", "114.08.15", "114.09.30"),
    ("龍眼：去年產季", "龍眼", "114.08.01", "114.09.30"),
    ("綠竹筍：今年產季", "綠竹筍", "115.05.01", "115.07.31"),
    ("文旦：只查一天（有些教學說一次只能查一天）", "文旦", "114.09.01", "114.09.01"),
]

for title, crop, start, end in tests:
    print("=" * 60)
    print(title)
    params = {"Crop": crop, "StartDate": start, "EndDate": end, "$top": 1000}
    try:
        resp = requests.get(URL, params=params, timeout=20)
        print("網址：", resp.url)
        print("HTTP 狀態碼：", resp.status_code)
        data = resp.json()
        print("筆數：", len(data))
        if data:
            print("欄位：", list(data[0].keys()))
            print("第一筆：", data[0])
            names = sorted({r.get("作物名稱") for r in data})
            print("出現的作物名稱：", names[:10])
    except Exception as e:
        print("失敗：", type(e).__name__, e)
