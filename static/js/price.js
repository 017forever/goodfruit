// 作物頁：向後端 /api/price 取行情，畫走勢圖（Chart.js）
document.addEventListener("DOMContentLoaded", async () => {
  const status = document.getElementById("price-status");
  const body = document.getElementById("price-body");
  try {
    const res = await fetch(window.PRICE_URL);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "目前抓不到行情");
    document.getElementById("price-avg").textContent = data.avg;
    document.getElementById("price-period").textContent = `（${data.period}）`;
    document.getElementById("price-range").textContent = `${data.low}～${data.high}`;
    document.getElementById("price-days").textContent = data.days;
    document.getElementById("price-markets").textContent = "市場：" + data.markets.join("、");
    const recentBox = document.getElementById("price-recent");
    if (data.recent) {
      recentBox.innerHTML = `<strong>近 30 天參考：${data.recent.avg} 元/公斤</strong>`
        + `<br><span class="small">（${data.recent.days} 個交易日）非產季貨少，價格通常比產季高，所以建議售價仍以產季平均計算。</span>`;
      recentBox.classList.remove("d-none");
    }
    status.classList.add("d-none");
    body.classList.remove("d-none");
    if (window.Chart) {
      new Chart(document.getElementById("price-chart"), {
        type: "line",
        data: {
          labels: data.series.map((d) => d.date),
          datasets: [{ label: "平均價（元/公斤）", data: data.series.map((d) => d.avg),
                       borderColor: "#C85A32", backgroundColor: "rgba(217,155,38,.18)",
                       fill: true, tension: 0.3, pointRadius: 2 }],
        },
        options: { plugins: { legend: { display: false } },
                   scales: { y: { title: { display: true, text: "元/公斤" } } } },
      });
    }
  } catch (err) {
    status.textContent = err.message + "（可能是農業部 API 暫時無法連線）";
  }
});
