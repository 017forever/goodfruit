// AI 小幫手：把問題送到後端 /api/ai/chat，後端再帶著本站資料問 Groq
document.addEventListener("DOMContentLoaded", () => {
  const panel = document.getElementById("chat-panel");
  const toggle = document.getElementById("chat-toggle");
  const log = document.getElementById("chat-log");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const chips = document.getElementById("chat-chips");
  const history = [];   // 最近的對話，讓 AI 看得懂「那龍眼呢？」這種接續的問題
  let busy = false;

  function open(show) {
    panel.classList.toggle("d-none", !show);
    toggle.classList.toggle("d-none", show);
    if (show) input.focus();
  }
  toggle.addEventListener("click", () => open(true));
  document.getElementById("chat-close").addEventListener("click", () => open(false));

  // 保險：就算 AI 還是用了 Markdown，也轉成好讀的純文字
  function plain(t) {
    return t.replace(/\*\*(.+?)\*\*/g, "$1")
            .replace(/^#+\s*/gm, "")
            .replace(/^\s*[-*]\s+/gm, "・");
  }

  function add(text, who) {
    const div = document.createElement("div");
    div.className = "msg " + who;
    div.textContent = text;   // 用 textContent，不把 AI 回答當 HTML，避免被插入程式碼
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
    return div;
  }

  async function ask(question) {
    if (busy || !question) return;
    busy = true;
    chips.classList.add("d-none");
    add(question, "me");
    const wait = add("思考中…", "bot wait");
    try {
      const res = await fetch(window.CHAT_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: question, history: history.slice(-6) }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "AI 暫時無法使用");
      wait.textContent = plain(data.answer);
      wait.classList.remove("wait");
      history.push({ role: "user", content: question }, { role: "assistant", content: data.answer });
    } catch (err) {
      wait.textContent = err.message;
      wait.classList.replace("wait", "err");
    }
    busy = false;
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = input.value.trim();
    input.value = "";
    ask(q);
  });
  chips.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => ask(b.textContent)));
});
