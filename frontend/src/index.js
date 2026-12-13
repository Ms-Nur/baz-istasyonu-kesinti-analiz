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
