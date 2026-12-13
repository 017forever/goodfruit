// 上架表單：依作物顯示瑕疵選項、呼叫 AI 產生介紹（ch3 DOM、fetch 呼叫後端 API）
document.addEventListener("DOMContentLoaded", () => {
  const crop = document.getElementById("crop_id");
  const datalist = document.getElementById("defect-options");
  const btn = document.getElementById("ai-btn");
  const status = document.getElementById("ai-status");

  function fillDefects() {
    const opt = crop.selectedOptions[0];
    const defects = opt && opt.dataset.defects ? opt.dataset.defects.split("|") : [];
    datalist.innerHTML = "";
    defects.forEach((d) => {
      const o = document.createElement("option");
      o.value = d;
      datalist.appendChild(o);
    });
  }
  // 龍眼有「鮮果」和「龍眼乾」兩種行情，選龍眼時才顯示形態選單
  const variantWrap = document.getElementById("variant-wrap");
  const variantSel = document.getElementById("price_variant");
  function fillVariants() {
    const opt = crop.selectedOptions[0];
    const variants = opt && opt.dataset.variants ? JSON.parse(opt.dataset.variants) : [];
    const current = variantSel.value || variantSel.dataset.current;
    variantSel.innerHTML = "";
    variants.forEach((v) => {
      const o = document.createElement("option");
      o.value = v.key;
      o.textContent = v.label;
      if (v.key === current) o.selected = true;
      variantSel.appendChild(o);
    });
    variantWrap.classList.toggle("d-none", variants.length <= 1);
  }
  crop.addEventListener("change", () => { fillDefects(); fillVariants(); });
  fillDefects();
  fillVariants();

  // 定價助手：呼叫後端 /api/price/<作物>，用批發行情算建議售價
  const priceBtn = document.getElementById("price-btn");
  const priceResult = document.getElementById("price-result");
  priceBtn.addEventListener("click", async () => {
    const kg = document.getElementById("unit_kg").value;
    const level = document.getElementById("defect_level").value;
    priceResult.classList.remove("d-none");
    if (!crop.value || !kg) {
      priceResult.textContent = "請先選擇作物，並填寫每單位重量。";
      return;
    }
    priceBtn.disabled = true;
    priceResult.textContent = "查詢農業部批發行情中…";
    try {
      const url = window.PRICE_BASE.replace("CROP", encodeURIComponent(crop.value)) +
        `?kg=${encodeURIComponent(kg)}&level=${encodeURIComponent(level)}&variant=${encodeURIComponent(variantSel.value || "fresh")}`;
      const res = await fetch(url);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "查不到行情");
      const s = data.suggestion;
      priceResult.innerHTML =
        `${data.period}${data.crop}批發平均價 <b>${data.avg}</b> 元/公斤 × ${s.kg} 公斤 × ${s.factor}（${s.level_label}）` +
        ` ＝ 建議售價 <b>NT$ ${s.price}</b>。已幫你填入售價欄，可以再自己調整。`;
      document.getElementById("price").value = s.price;
    } catch (err) {
      priceResult.textContent = err.message;
    } finally {
      priceBtn.disabled = false;
    }
  });

  btn.addEventListener("click", async () => {
    btn.disabled = true;
    status.textContent = "AI 撰寫中…";
    try {
      const res = await fetch(window.AI_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          crop_id: crop.value,
          title: document.getElementById("title").value,
          defect_type: document.getElementById("defect_type").value,
          note: document.getElementById("note").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "AI 暫時無法使用");
      document.getElementById("description").value = data.text;
      status.textContent = "完成，可以再自己修改。";
    } catch (err) {
      status.textContent = err.message;
    } finally {
      btn.disabled = false;
    }
  });
});
