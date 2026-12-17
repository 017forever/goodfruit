# AI 寫商品介紹（ch7 的 System Prompt、超參數，改用 Groq 雲端 API）
import os

SYSTEM_PROMPT = """你是台南格外品網站「好果不看臉」的商品文案助理。
規則：
1. 只能使用使用者提供的作物資料與瑕疵說明，不可以編造產地、價格、甜度或功效。
2. 一定要誠實寫出瑕疵是什麼，並說明它只影響外觀、不影響食用（資料有寫才可以這樣說）。
3. 用繁體中文，語氣親切，80～120 字，不要用表情符號。
"""


class AIError(Exception):
    pass


# Groq 在 2026/8/16 停用了 llama-3.1-8b-instant 與 llama-3.3-70b-versatile，
# 官方建議改用 openai/gpt-oss-20b 與 openai/gpt-oss-120b。模型名稱可在 .env 調整。
DEFAULT_MODEL = "openai/gpt-oss-20b"
DEFAULT_CHAT_MODEL = "openai/gpt-oss-120b"


def _complete(client, model, messages, temperature, max_tokens):
    """呼叫 Groq。gpt-oss 是會先「思考」的模型，思考也會用掉 token，
    所以把思考程度設成 low、並留足夠的 max_tokens，避免答案被截斷變成空白。"""
    kwargs = dict(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
    if "gpt-oss" in model:
        kwargs["reasoning_effort"] = "low"
    resp = client.chat.completions.create(**kwargs)
    text = (resp.choices[0].message.content or "").strip()
    if not text:
        raise AIError("AI 沒有產生回答，請再試一次。")
    return text


def generate_description(crop, title, defect_type, note):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise AIError("尚未設定 GROQ_API_KEY，請先在 .env 或 Render 環境變數填入金鑰。")

    from groq import Groq, RateLimitError

    facts = (
        f"作物：{crop['name']}\n產區：台南市{crop['district']}\n產季：{crop['season']}\n"
        f"作物介紹：{crop['intro']}\n商品名稱：{title}\n瑕疵類型：{defect_type}\n"
        f"農家補充說明：{note or '無'}"
    )
    from groq import NotFoundError

    client = Groq(api_key=api_key)
    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL)
    try:
        return _complete(client, model, [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": facts + "\n\n請寫一段商品介紹。"},
        ], temperature=0.4, max_tokens=1024)   # 溫度調低讓文案穩定、不亂發揮（ch7 超參數）
    except AIError:
        raise
    except RateLimitError:
        raise AIError("AI 使用量已達免費上限，請稍後再試。")
    except NotFoundError:
        raise AIError(f"Groq 找不到模型「{model}」，可能已停用，請到 console.groq.com/docs/models 查目前的模型，改 .env 的 GROQ_MODEL。")
    except Exception as e:  # 網路或金鑰錯誤
        raise AIError(f"AI 暫時無法使用：{e.__class__.__name__}")


# ---------- AI 小幫手（每頁右下角的聊天泡泡） ----------
CHAT_PROMPT = """你是台南格外品惜食平台「好果不看臉」的 AI 小幫手。
規則：
1. 一律使用「繁體中文」（台灣用語）回答，絕對不可以出現簡體字。
2. 只能根據下面【網站資料】回答，不可以自己編造。如果資料只和問題部分相關（例如問吃法，資料只有挑選與保存），先提供相關的部分，再說明其他部分沒有資料（不可以自己補充資料以外的吃法、料理方式、功效或數字）；完全沒有相關資料時，才說「這個問題我沒有資料，建議查看網站頁面或詢問農家」。
3. 價格只能使用【網站資料】裡的批發行情數字，並說明那是批發價、期間與單位（元/公斤），不是零售價。
4. 回答營養或健康問題時，只能說資料裡寫的好處與注意事項，最後提醒「有疾病或正在服藥的人請先諮詢醫師或營養師」。不做診斷、不推薦藥物。
5. 只回答和本網站、三種作物（文旦柚、龍眼、綠竹筍）、格外品、上架與預購有關的問題；其他問題禮貌地說明你只能回答這些。
6. 回答簡短清楚，150 字以內為主，不要用表情符號。
7. 只輸出純文字，不要使用 Markdown 符號（例如 **、#、- 開頭的清單）；需要條列時，每項另起一行並以「・」開頭。

【網站資料】
{context}
"""


def to_plain(text):
    """把 AI 偶爾仍會輸出的 Markdown 符號轉成純文字，聊天泡泡比較好讀。"""
    import re
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*[-*]\s+", "・", text, flags=re.M)
    return text.strip()


def chat(context, history, message):
    """history：[{"role": "user"/"assistant", "content": "..."}]，只保留最近幾輪。"""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise AIError("尚未設定 GROQ_API_KEY，AI 小幫手暫時無法使用。")

    from groq import Groq, NotFoundError, RateLimitError

    messages = [{"role": "system", "content": CHAT_PROMPT.format(context=context)}]
    messages += history + [{"role": "user", "content": message}]
    client = Groq(api_key=api_key)
    # 先用回答品質較好的大模型；如果該模型無法使用，改用較小的預設模型
    models = [os.getenv("GROQ_CHAT_MODEL", DEFAULT_CHAT_MODEL), os.getenv("GROQ_MODEL", DEFAULT_MODEL)]
    last_error = None
    for model in dict.fromkeys(models):
        try:
            # 低溫度：照資料回答、少發揮
            return to_plain(_complete(client, model, messages, temperature=0, max_tokens=1500))  # 溫度 0：每次回答盡量一致、不發揮
        except RateLimitError:
            raise AIError("AI 使用量已達免費上限，請稍後再試。")
        except Exception as e:  # 模型不存在、網路錯誤等，換下一個模型試試
            last_error = e
    if isinstance(last_error, NotFoundError):
        raise AIError("Groq 找不到設定的模型（" + "、".join(dict.fromkeys(models)) + "），可能已停用，"
                      "請到 console.groq.com/docs/models 查目前的模型，改 .env 的 GROQ_CHAT_MODEL。")
    if isinstance(last_error, AIError):
        raise last_error
    raise AIError(f"AI 暫時無法使用：{last_error.__class__.__name__}")
