import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import App from './App';
import reportWebVitals from './reportWebVitals';

// Oturum süresi dolunca (token geçersiz -> HTTP 401) eski token ile açılan sayfa
// hatalı yanıtlarla beyaz ekranda kalıyordu: oturumu kapatıp giriş ekranına dön.
const _orijinalFetch = window.fetch.bind(window);
window.fetch = async (...args) => {
  const yanit = await _orijinalFetch(...args);
  const url = String(args[0]?.url || args[0] || "");
  if (yanit.status === 401 && localStorage.getItem("token") && !/\/(giris|login)/.test(url)) {
    localStorage.removeItem("token");
    localStorage.removeItem("kullanici");
    window.location.reload();
  }
  return yanit;
};

// 15 dk hareketsizlik / sayfa kapalı kalma -> otomatik çıkış.
// Son işlem zamanı localStorage'da tutulur; sayfa 15 dk'dan sonra açılırsa da çıkış yapılır.
const BOSTA_LIMIT_MS = 15 * 60 * 1000;
const cikisYap = () => {
  localStorage.removeItem("token");
  localStorage.removeItem("kullanici");
  localStorage.removeItem("sonIslem");
  window.location.reload();
};
const sonIslemOku = () => Number(localStorage.getItem("sonIslem") || 0);
if (localStorage.getItem("token") && Date.now() - sonIslemOku() > BOSTA_LIMIT_MS) {
  localStorage.removeItem("token");
  localStorage.removeItem("kullanici");
}
localStorage.setItem("sonIslem", String(Date.now()));
let _sonYazma = 0;
const islemKaydet = () => {
  const simdi = Date.now();
  if (simdi - _sonYazma > 10000) { _sonYazma = simdi; localStorage.setItem("sonIslem", String(simdi)); }
};
["click", "keydown", "mousemove", "scroll", "touchstart"].forEach(ev =>
  window.addEventListener(ev, islemKaydet, { passive: true }));
setInterval(() => {
  if (localStorage.getItem("token") && Date.now() - sonIslemOku() > BOSTA_LIMIT_MS) cikisYap();
}, 30000);

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);

// If you want to start measuring performance in your app, pass a function
// to log results (for example: reportWebVitals(console.log))
// or send to an analytics endpoint. Learn more: https://bit.ly/CRA-vitals
reportWebVitals();
