/* @@THEME@@ */
(() => {
  const htmlEl = document.documentElement;
  const sel = document.getElementById('theme-select');
  const valid = new Set(['ai', 'dusk']);
  const saved = localStorage.getItem('gse-theme');
  const initial = (saved && valid.has(saved)) ? saved : 'ai';
  htmlEl.setAttribute('data-theme', initial);
  if (sel) {
    sel.value = initial;
    sel.addEventListener('change', () => {
      const next = valid.has(sel.value) ? sel.value : 'ai';
      htmlEl.setAttribute('data-theme', next);
      localStorage.setItem('gse-theme', next);
    });
  }
})();

/* @@READER@@ */
const toc = document.getElementById('toc');
document.getElementById('toc-btn').onclick = () => toc.classList.toggle('hidden');
if (window.innerWidth <= 640) toc.classList.add('hidden');
toc.querySelectorAll('a').forEach(a => {
  a.addEventListener('click', () => { if (window.innerWidth <= 640) toc.classList.add('hidden'); });
});

// Lightbox
const lb = document.getElementById('lightbox');
const lbImg = document.getElementById('lb-img');
const lbCap = document.getElementById('lb-cap');
document.querySelectorAll('img.zoomable').forEach(img => {
  img.onclick = () => { lbImg.src = img.src; lbCap.textContent = img.alt; lb.classList.add('open'); };
});
lb.onclick = () => lb.classList.remove('open');
document.addEventListener('keydown', e => { if (e.key === 'Escape') lb.classList.remove('open'); });

// Glossary hover/focus/click tooltip
const gTip = document.getElementById('glossary-tip');
let tipHideTimer = null;
function cancelHideTip() {
  if (tipHideTimer) { clearTimeout(tipHideTimer); tipHideTimer = null; }
}
function scheduleHideTip() {
  cancelHideTip();
  tipHideTimer = setTimeout(() => { gTip.style.display = 'none'; }, 180);
}
function showTip(el) {
  cancelHideTip();
  const link = el.dataset.href
    ? '<div><a class="tip-link" href="' + el.dataset.href + '">在术语表中查看 →</a></div>'
    : '';
  gTip.innerHTML = '<strong>' + el.dataset.term + '</strong>' + el.dataset.tip + link;
  gTip.style.display = 'block';
  const r = el.getBoundingClientRect();
  const tw = gTip.offsetWidth, th = gTip.offsetHeight;
  let left = Math.min(Math.max(12, r.left), window.innerWidth - tw - 12);
  let top = r.bottom + 8;
  if (top + th > window.innerHeight - 12) top = Math.max(12, r.top - th - 8);
  gTip.style.left = left + 'px';
  gTip.style.top = top + 'px';
}
function hideTip() { cancelHideTip(); gTip.style.display = 'none'; }
gTip.addEventListener('mouseenter', cancelHideTip);
gTip.addEventListener('mouseleave', scheduleHideTip);
gTip.addEventListener('click', e => e.stopPropagation());
document.querySelectorAll('.glossary-term').forEach(el => {
  el.addEventListener('mouseenter', () => showTip(el));
  el.addEventListener('mouseleave', scheduleHideTip);
  el.addEventListener('focus', () => showTip(el));
  el.addEventListener('blur', scheduleHideTip);
  el.addEventListener('click', e => { e.stopPropagation(); showTip(el); });
});
document.addEventListener('click', hideTip);

/* @@SEARCH@@ */
(() => {
  const box = document.getElementById('search-box');
  const panel = document.getElementById('search-panel');
  const input = document.getElementById('search-input');
  const resultsEl = document.getElementById('search-results');
  const countEl = document.getElementById('search-count');
  if (!box || !panel || !input || !resultsEl) return;

  const indexData = Array.isArray(window.GSE_SEARCH_INDEX) ? window.GSE_SEARCH_INDEX : [];
  let activeIdx = -1;

  function escHtml(s) {
    return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  function escRe(s) {
    return s.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&');
  }
  function highlight(text, terms) {
    let out = escHtml(text);
    for (const t of terms) {
      if (!t) continue;
      out = out.replace(new RegExp('(' + escRe(escHtml(t)) + ')', 'gi'), '<mark>$1</mark>');
    }
    return out;
  }
  function makeSnippet(text, terms) {
    if (!text) return '';
    const lower = text.toLowerCase();
    let pos = -1;
    for (const t of terms) {
      const i = lower.indexOf(t);
      if (i !== -1 && (pos === -1 || i < pos)) pos = i;
    }
    const start = pos > 36 ? pos - 36 : 0;
    const end = Math.min(text.length, start + 130);
    return (start > 0 ? '…' : '') + text.slice(start, end) + (end < text.length ? '…' : '');
  }
  function openPanel() { panel.classList.add('open'); }
  function closePanel() { panel.classList.remove('open'); activeIdx = -1; }
  function setActive(idx) {
    const items = resultsEl.querySelectorAll('.search-item');
    if (!items.length) { activeIdx = -1; return; }
    activeIdx = (idx + items.length) % items.length;
    items.forEach((el, i) => el.classList.toggle('active', i === activeIdx));
    items[activeIdx].scrollIntoView({ block: 'nearest' });
  }
  function runSearch() {
    const q = input.value.trim();
    if (!q) {
      closePanel();
      resultsEl.innerHTML = '';
      countEl.textContent = '直接输入即可检索全书';
      return;
    }
    openPanel();
    const terms = q.toLowerCase().split(/\\s+/).filter(Boolean);
    const hits = [];
    for (const item of indexData) {
      const hLower = (item.heading || '').toLowerCase();
      const dLower = (item.docTitle || '').toLowerCase();
      const tLower = (item.text || '').toLowerCase();
      const combined = hLower + ' ' + dLower + ' ' + tLower;
      if (!terms.every(t => combined.includes(t))) continue;
      let score = 0;
      for (const t of terms) {
        if (hLower.includes(t)) score += 10;
        if (dLower.includes(t)) score += 4;
        if (tLower.includes(t)) score += 1;
      }
      hits.push({ item, score });
    }
    hits.sort((a, b) => b.score - a.score);
    const shown = hits.slice(0, 30);
    countEl.textContent = `找到 ${hits.length} 条结果` + (hits.length > shown.length ? `（显示前 ${shown.length} 条）` : '');
    if (!shown.length) {
      resultsEl.innerHTML = '<div class="search-empty">没有匹配的内容，换个关键词试试</div>';
      activeIdx = -1;
      return;
    }
    resultsEl.innerHTML = shown.map(({ item }) => {
      const href = item.anchor ? `${item.file}#${item.anchor}` : item.file;
      const snip = makeSnippet(item.text || '', terms);
      return `<a class="search-item" href="${escHtml(href)}">` +
        `<div class="search-item-head">` +
        `<span class="search-item-badge">${escHtml(item.badge)}</span>` +
        `<span>${highlight(item.heading || item.docTitle, terms)}</span>` +
        `<span class="search-item-doc">${escHtml(item.docTitle)}</span>` +
        `</div>` +
        (snip ? `<div class="search-item-snip">${highlight(snip, terms)}</div>` : '') +
        `</a>`;
    }).join('');
    activeIdx = 0;
    const first = resultsEl.querySelector('.search-item');
    if (first) first.classList.add('active');
    resultsEl.querySelectorAll('.search-item').forEach(el => {
      el.addEventListener('click', () => closePanel());
    });
  }
  input.addEventListener('input', runSearch);
  input.addEventListener('focus', () => { if (input.value.trim()) runSearch(); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(activeIdx + 1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(activeIdx - 1); }
    else if (e.key === 'Enter') {
      const cur = resultsEl.querySelector('.search-item.active');
      if (cur) { e.preventDefault(); closePanel(); window.location.href = cur.getAttribute('href'); }
    } else if (e.key === 'Escape') { closePanel(); input.blur(); }
  });
  document.addEventListener('click', e => {
    if (!box.contains(e.target)) closePanel();
  });
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      input.focus();
      input.select();
    } else if (e.key === '/' && document.activeElement !== input) {
      const tag = (document.activeElement && document.activeElement.tagName || '').toLowerCase();
      if (tag !== 'input' && tag !== 'textarea') {
        e.preventDefault();
        input.focus();
      }
    }
  });
})();
