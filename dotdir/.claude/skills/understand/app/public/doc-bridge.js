'use strict';
// 設計書の中で動く小さな橋（自分用に追加。UPSTREAM.md を参照）。
// サーバーが設計書の <head> の直後に差し込む。合言葉は持たず、選んだ文を外枠へ送るだけ。
(function () {
  // sandbox の中では保存領域に触れると例外になり、設計書のスクリプト（配色の切り替えなど）が止まる。
  // その場限りの入れ物に差し替えて、設計書をそのまま動かす。
  function memoryStorage() {
    const m = new Map();
    return {
      getItem: (k) => (m.has(String(k)) ? m.get(String(k)) : null),
      setItem: (k, v) => { m.set(String(k), String(v)); },
      removeItem: (k) => { m.delete(String(k)); },
      clear: () => { m.clear(); },
      key: (i) => Array.from(m.keys())[i] ?? null,
      get length() { return m.size; },
    };
  }
  for (const name of ['localStorage', 'sessionStorage']) {
    try { window[name].getItem('understand'); } catch (_) {
      try { Object.defineProperty(window, name, { value: memoryStorage(), configurable: true }); } catch (_) { /* 差し替えられなければそのまま */ }
    }
  }

  // 選んだ文を外枠へ送る。外枠は送り元が自分の iframe かを確かめ、文字としてだけ扱う
  const MAX = 2000;
  let last = '';
  function report() {
    const text = String(window.getSelection() || '').trim();
    if (!text || text === last) return;
    last = text;
    window.parent.postMessage({ type: 'understand-select', text: text.slice(0, MAX) }, '*');
  }
  document.addEventListener('mousedown', () => { last = ''; });
  document.addEventListener('mouseup', () => setTimeout(report, 0));
  document.addEventListener('keyup', (e) => { if (e.shiftKey) report(); });
})();
