// 商品列表篩選（ch3 DOM 與事件）：不重新載入頁面，直接隱藏不符合的卡片
document.addEventListener("DOMContentLoaded", () => {
  const buttons = document.querySelectorAll("#filters [data-filter]");
  const cards = document.querySelectorAll(".product-card");
  const emptyMsg = document.getElementById("empty-msg");

  function apply(crop) {
    let shown = 0;
    cards.forEach((card) => {
      const match = !crop || card.dataset.crop === crop;
      card.classList.toggle("d-none", !match);
      if (match) shown++;
    });
    buttons.forEach((b) => {
      const active = b.dataset.filter === crop;
      b.classList.toggle("btn-brand", active);
      b.classList.toggle("btn-outline-brand", !active);
    });
    if (emptyMsg) emptyMsg.classList.toggle("d-none", shown > 0);
  }

  buttons.forEach((b) => b.addEventListener("click", () => apply(b.dataset.filter)));
  apply(window.INITIAL_FILTER || "");
});
