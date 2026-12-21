// Tasarım taslağındaki ortak görsel parçalar (yalnız görünüm).
export const RENK = {
  metin: "#0F172A", ikincil: "#556070", cizgi: "#E2E8F0", ince: "#EEF2F6", vurgu: "#0369A1",
  ok: "#0F766E", warn: "#B45309", bad: "#B91C1C", info: "#1D4ED8",
};
const CHIP = {
  ok: ["#E6F4F1", "#0F766E"], warn: ["#FEF3E2", "#B45309"], bad: ["#FDECEC", "#B91C1C"],
  info: ["#E8EFFD", "#1D4ED8"], mut: ["#EEF2F6", "#475569"],
};
export const BASLIK_F = "'Space Grotesk', Inter, sans-serif";

export function Chip({ tur = "mut", children, style }) {
  const [bg, c] = CHIP[tur] || CHIP.mut;
  return (
    <span style={{ display: "inline-flex", alignItems: "center", height: 22, padding: "0 8px", borderRadius: 999,
      background: bg, color: c, fontSize: 11.5, fontWeight: 600, whiteSpace: "nowrap", ...style }}>{children}</span>
  );
}

export function Tiles({ children, style }) {
  return <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 14, marginBottom: 18, ...style }}>{children}</div>;
}

export function Tile({ etiket, deger, birim, baglam, chip, chipTur, onClick, aktif }) {
  return (
    <div onClick={onClick} role={onClick ? "button" : undefined} tabIndex={onClick ? 0 : undefined}
      style={{ background: "#fff", border: `1px solid ${aktif ? RENK.vurgu : RENK.cizgi}`, borderRadius: 12, padding: "16px 18px",
        display: "flex", flexDirection: "column", gap: 6, cursor: onClick ? "pointer" : "default", minWidth: 0,
        boxShadow: aktif ? "0 0 0 3px rgba(3,105,161,.12)" : "0 1px 2px rgba(15,23,42,.04)" }}>
      <div style={{ fontSize: 11.5, fontWeight: 600, letterSpacing: ".05em", textTransform: "uppercase", color: RENK.ikincil }}>{etiket}</div>
      <div style={{ display: "flex", alignItems: "baseline", gap: 6 }}>
        <span style={{ fontFamily: BASLIK_F, fontSize: 30, fontWeight: 600, color: RENK.metin, lineHeight: 1.1 }}>{deger ?? "—"}</span>
        {birim && <span style={{ fontSize: 14, color: RENK.ikincil, fontWeight: 500 }}>{birim}</span>}
      </div>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8, minHeight: 22 }}>
        <span style={{ fontSize: 12.5, color: RENK.ikincil, lineHeight: 1.35 }}>{baglam}</span>
        {chip && <Chip tur={chipTur}>{chip}</Chip>}
      </div>
    </div>
  );
}

export function Kart({ baslik, alt, sag, children, style, govdeStyle, className }) {
  return (
    <section className={className} style={{ background: "#fff", border: `1px solid ${RENK.cizgi}`, borderRadius: 12, padding: "18px 20px",
      boxShadow: "0 1px 2px rgba(15,23,42,.04)", marginBottom: 18, minWidth: 0, ...style }}>
      {(baslik || sag) && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap", marginBottom: 14 }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 3, minWidth: 0 }}>
            {baslik && <h2 style={{ margin: 0, fontSize: 16, fontWeight: 600, color: RENK.metin }}>{baslik}</h2>}
            {alt && <div style={{ fontSize: 12.5, color: RENK.ikincil }}>{alt}</div>}
          </div>
          {sag && <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>{sag}</div>}
        </div>
      )}
      <div style={govdeStyle}>{children}</div>
    </section>
  );
}

export function Seg({ secenekler, deger, onChange, kucuk }) {
  return (
    <div role="group" style={{ display: "inline-flex", gap: 2, padding: 3, background: "#E8ECF2", borderRadius: 9 }}>
      {secenekler.map(([id, ad]) => (
        <button key={id} type="button" onClick={() => onChange(id)} aria-pressed={deger === id}
          style={{ height: kucuk ? 28 : 32, padding: "0 12px", border: 0, borderRadius: 7, cursor: "pointer", fontSize: 12.5, fontWeight: 600,
            fontFamily: "inherit", background: deger === id ? "#fff" : "transparent", color: deger === id ? RENK.metin : RENK.ikincil,
            boxShadow: deger === id ? "0 1px 2px rgba(15,23,42,.12)" : "none" }}>{ad}</button>
      ))}
    </div>
  );
}

export function Btn({ ana, children, style, ...p }) {
  return (
    <button type="button" {...p}
      style={{ height: 34, padding: "0 14px", borderRadius: 8, fontSize: 13, fontWeight: 600, fontFamily: "inherit", cursor: p.disabled ? "default" : "pointer",
        border: `1px solid ${ana ? RENK.vurgu : "#CBD5E1"}`, background: ana ? RENK.vurgu : "#fff", color: ana ? "#fff" : RENK.metin,
        opacity: p.disabled ? 0.55 : 1, whiteSpace: "nowrap", ...style }}>{children}</button>
  );
}

// "2026-12-13" → "13.12.2026"
export const trTarih = (s) => (s ? `${s.slice(8, 10)}.${s.slice(5, 7)}.${s.slice(0, 4)}` : "—");
export const gunFarki = (a, b) => (a && b ? Math.round((new Date(b) - new Date(a)) / 86400000) : null);

// %99,986 biçimi
export const yuzde = (v, h = 3) => (v == null ? "—" : `%${Number(v).toFixed(h).replace(".", ",")}`);

// Basit sütun grafik (taslak stili). veri: [{etiket, deger, renk}]
export function SutunGrafik({ veri, yukseklik = 170, birim = "" }) {
  const max = Math.max(1, ...veri.map((d) => d.deger));
  return (
    <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: yukseklik, padding: "6px 0 0" }}>
      {veri.map((d) => (
        <div key={d.etiket} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4, minWidth: 0 }} title={`${d.etiket}: ${d.deger}${birim}`}>
          <span style={{ fontSize: 11, fontWeight: 600, color: "#334155" }}>{d.deger}</span>
          <span style={{ width: "100%", maxWidth: 46, height: Math.max(2, (d.deger / max) * (yukseklik - 44)), background: d.renk || "#0369A1", borderRadius: "4px 4px 0 0" }} />
          <span style={{ fontSize: 11, color: "#556070", whiteSpace: "nowrap" }}>{d.etiket}</span>
        </div>
      ))}
    </div>
  );
}
