// PNG çıktıları için ortak yakalama: kaydırmalı/taşan iç alanlar geçici olarak açılır, öğenin TAM genişlik ve
// yüksekliği yakalanır; sayfa kaydırması hesaba katılır. Böylece sağdan/soldan kesilme ve kayma olmaz.
// window.html2canvas çağıran yer tarafından yüklenmiş olmalıdır.
export async function pngTuval(el, arka = "#ffffff") {
  if (!el) throw new Error("Öğe bulunamadı");
  const degisen = [];
  const ac = (n) => {
    const cs = window.getComputedStyle(n);
    const tasiyor = n.scrollWidth > n.clientWidth + 1 || n.scrollHeight > n.clientHeight + 1;
    if (tasiyor && (cs.overflowX !== "visible" || cs.overflowY !== "visible" || cs.maxHeight !== "none")) {
      degisen.push([n, n.style.overflow, n.style.overflowX, n.style.overflowY, n.style.maxHeight]);
      n.style.overflow = "visible"; n.style.overflowX = "visible"; n.style.overflowY = "visible"; n.style.maxHeight = "none";
    }
  };
  ac(el);
  el.querySelectorAll("*").forEach(ac);
  // Mutlak konumlu öğeler (not kutusu vb.) sağa/aşağı taşıyorsa yakalama alanı o kadar genişletilir
  const r0 = el.getBoundingClientRect();
  let sag = el.scrollWidth, alt = el.scrollHeight;
  el.querySelectorAll("*").forEach((n) => {
    const r = n.getBoundingClientRect();
    if (!r.width || !r.height) return;
    sag = Math.max(sag, r.right - r0.left); alt = Math.max(alt, r.bottom - r0.top);
  });
  try {
    return await window.html2canvas(el, {
      backgroundColor: arka, scale: 2, useCORS: true,
      width: Math.ceil(sag), height: Math.ceil(alt),
    });
  } finally {
    degisen.forEach(([n, o, ox, oy, mh]) => { n.style.overflow = o; n.style.overflowX = ox; n.style.overflowY = oy; n.style.maxHeight = mh; });
  }
}
