// 捲動動畫：元素進入畫面時加上 .in（IntersectionObserver），數字由 0 跑到目標值
document.addEventListener("DOMContentLoaded", () => {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function countUp(el) {
    const target = parseFloat(el.dataset.count);
    const decimals = (el.dataset.count.split(".")[1] || "").length;
    if (reduce || isNaN(target)) { el.textContent = el.dataset.count; return; }
    const start = performance.now();
    const duration = 1200;
    function tick(now) {
      const t = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = (target * eased).toFixed(decimals);
      if (t < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  const items = document.querySelectorAll(".reveal, [data-count]");
  if (!("IntersectionObserver" in window)) {
    items.forEach((el) => { el.classList.add("in"); if (el.dataset.count) el.textContent = el.dataset.count; });
    return;
  }
  const io = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      el.classList.add("in");
      if (el.dataset.count) countUp(el);
      io.unobserve(el);
    });
  }, { threshold: 0.15 });
  items.forEach((el) => io.observe(el));
});
