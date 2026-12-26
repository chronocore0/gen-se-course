/* @@THEME@@ */
(() => {
  const htmlEl = document.documentElement;
  const btn = document.getElementById('theme-toggle');
  const KEY = 'gse-theme';
  let saved = null;
  try { saved = localStorage.getItem(KEY); } catch (_) {}
  const initial = saved === 'dark' ? 'dark' : 'light';

  function applyTheme(next) {
    htmlEl.setAttribute('data-theme', next);
    if (btn) {
      btn.setAttribute('aria-pressed', next === 'dark' ? 'true' : 'false');
      btn.setAttribute('title', next === 'dark' ? '切换为浅色模式' : '切换为深色护眼模式');
    }
    try { localStorage.setItem(KEY, next); } catch (_) {}
  }

  applyTheme(initial);
  if (btn) {
    btn.addEventListener('click', () => {
      const cur = htmlEl.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
      applyTheme(cur === 'dark' ? 'light' : 'dark');
    });
  }
})();

/* @@PROGRESS@@ */
window.GSE_PROGRESS = (() => {
  const KEY = 'gse-progress-v1';
  function load() {
    try {
      const raw = localStorage.getItem(KEY);
      if (!raw) return { last: null, read: [] };
      const parsed = JSON.parse(raw);
      return {
        last: parsed && parsed.last && parsed.last.num ? parsed.last : null,
        read: Array.isArray(parsed && parsed.read) ? Array.from(new Set(parsed.read.map(String))) : []
      };
    } catch (_) {
      return { last: null, read: [] };
    }
  }
  function save(state) {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (_) {}
  }
  function setLast(num, file, title) {
    const s = load();
    s.last = { num: String(num), file: String(file), title: String(title) };
    save(s);
    return s;
  }
  function markRead(num) {
    const s = load();
    const id = String(num);
    if (!s.read.includes(id)) {
      s.read.push(id);
      save(s);
    }
    return s;
  }
  function unmarkRead(num) {
    const s = load();
    const id = String(num);
    s.read = s.read.filter(x => x !== id);
    save(s);
    return s;
  }
  function clear() {
    try { localStorage.removeItem(KEY); } catch (_) {}
    return { last: null, read: [] };
  }
  return { load, setLast, markRead, unmarkRead, clear };
})();

/* @@INDEX@@ */
(() => {
  const progressApi = window.GSE_PROGRESS;
  const cards = Array.from(document.querySelectorAll('.card[data-num]'));
  const cardByNum = new Map(cards.map(c => [c.dataset.num, c]));
  const totalCount = cards.length || 18;
  const firstCard = cards[0];
  const defaultHref = firstCard ? firstCard.dataset.file : '01_欢迎来到未来.html';
  const defaultTitle = firstCard ? firstCard.dataset.title : '欢迎来到未来';
  const defaultNum = firstCard ? firstCard.dataset.num : '01';

  const resumeCard = document.getElementById('resume-card');
  const resumeLink = document.getElementById('resume-link');
  const resumeLabel = document.getElementById('resume-label');
  const resumeProgress = document.getElementById('resume-progress');
  const progressFill = document.getElementById('progress-fill');
  const resumeCta = document.getElementById('resume-cta');
  const resumeReset = document.getElementById('resume-reset');

  function renderProgress() {
    if (!progressApi) return;
    const state = progressApi.load();
    const readSet = new Set(state.read);
    const last = state.last;
    const hasProgress = Boolean(last || readSet.size > 0);

    if (resumeCard && resumeLink && resumeLabel && resumeProgress && resumeCta) {
      resumeCard.classList.toggle('has-progress', hasProgress);
      if (hasProgress) {
        const matchedCard = last && cardByNum.get(last.num);
        const target = matchedCard
          ? { num: matchedCard.dataset.num, file: matchedCard.dataset.file, title: matchedCard.dataset.title }
          : (last || { num: defaultNum, file: defaultHref, title: defaultTitle });
        resumeLink.setAttribute('href', target.file);
        resumeLabel.textContent = `上次读到：${target.num} ${target.title}`;
        resumeProgress.textContent = `已读 ${readSet.size} / ${totalCount} 讲`;
        if (progressFill) {
          progressFill.style.width = `${Math.round((readSet.size / totalCount) * 100)}%`;
        }
        resumeCta.textContent = '继续阅读 →';
      } else {
        resumeLink.setAttribute('href', defaultHref);
        resumeLabel.textContent = `从头开始：${defaultNum} ${defaultTitle}`;
        resumeProgress.textContent = '';
        if (progressFill) progressFill.style.width = '0%';
        resumeCta.textContent = '开始阅读 →';
      }
    }

    cards.forEach(card => {
      const num = card.dataset.num;
      card.classList.toggle('is-read', readSet.has(num));
      card.classList.toggle('is-current', Boolean(last && last.num === num));
    });
  }

  cards.forEach(card => {
    const doneBtn = card.querySelector('.card-done-btn');
    if (doneBtn && progressApi) {
      doneBtn.addEventListener('click', e => {
        e.preventDefault();
        e.stopPropagation();
        progressApi.unmarkRead(card.dataset.num);
        renderProgress();
      });
    }
  });

  if (resumeReset && progressApi) {
    resumeReset.addEventListener('click', e => {
      e.preventDefault();
      e.stopPropagation();
      if (window.confirm('确定清空本地阅读进度吗？')) {
        progressApi.clear();
        renderProgress();
      }
    });
  }

  window.addEventListener('pageshow', renderProgress);
  renderProgress();

  // Inline topic hover highlight & click lock
  const pills = Array.from(document.querySelectorAll('.topic-pill[data-mod]'));
  let lockedMod = null;
  let hoverMod = null;

  function applyHighlight() {
    const activeMod = hoverMod || lockedMod;
    cards.forEach(card => {
      card.classList.remove('is-dimmed', 'is-highlighted');
      if (activeMod) {
        if (card.dataset.mod === activeMod) card.classList.add('is-highlighted');
        else card.classList.add('is-dimmed');
      }
    });
    pills.forEach(pill => {
      const isLocked = lockedMod === pill.dataset.mod;
      pill.classList.toggle('is-active', isLocked);
      pill.setAttribute('aria-pressed', isLocked ? 'true' : 'false');
    });
  }

  pills.forEach(pill => {
    pill.addEventListener('mouseenter', () => {
      hoverMod = pill.dataset.mod;
      applyHighlight();
    });
    pill.addEventListener('mouseleave', () => {
      hoverMod = null;
      applyHighlight();
    });
    pill.addEventListener('click', () => {
      const mod = pill.dataset.mod;
      lockedMod = lockedMod === mod ? null : mod;
      applyHighlight();
    });
  });

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && lockedMod) {
      lockedMod = null;
      hoverMod = null;
      applyHighlight();
    }
  });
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
  gTip.textContent = '';
  const strong = document.createElement('strong');
  strong.textContent = el.dataset.term || '';
  gTip.appendChild(strong);
  gTip.appendChild(document.createTextNode(el.dataset.tip || ''));
  if (el.dataset.href) {
    const linkWrap = document.createElement('div');
    const a = document.createElement('a');
    a.className = 'tip-link';
    a.setAttribute('href', el.dataset.href);
    a.textContent = '在术语表中查看 →';
    linkWrap.appendChild(a);
    gTip.appendChild(linkWrap);
  }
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

// Reading progress tracking on lecture pages
(() => {
  const api = window.GSE_PROGRESS;
  const num = document.body.dataset.lectureNum;
  const file = document.body.dataset.lectureFile;
  const title = document.body.dataset.lectureTitle;
  const toggleBtn = document.getElementById('read-toggle-btn');
  if (!api || !num || !file) return;

  api.setLast(num, file, title || file);
  let manualUnmarked = false;

  function syncBtn() {
    if (!toggleBtn) return;
    const isRead = api.load().read.includes(num);
    toggleBtn.classList.toggle('is-read', isRead);
    toggleBtn.setAttribute('aria-pressed', isRead ? 'true' : 'false');
    toggleBtn.setAttribute('title', isRead ? '点击取消本讲已读标记' : '手动将本讲标为已读');
    toggleBtn.innerHTML = isRead
      ? '<span class="read-icon" aria-hidden="true">✓</span><span class="read-label-long">已读</span>'
      : '<span class="read-icon" aria-hidden="true">○</span><span class="read-label-long">标为已读</span>';
  }

  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      const isRead = api.load().read.includes(num);
      if (isRead) {
        api.unmarkRead(num);
        manualUnmarked = true;
      } else {
        api.markRead(num);
        manualUnmarked = false;
      }
      syncBtn();
    });
  }

  let scrollTimer = null;
  function checkAutoRead() {
    if (manualUnmarked) return;
    const docH = document.documentElement.scrollHeight;
    if (docH <= 0) return;
    const ratio = (window.scrollY + window.innerHeight) / docH;
    if (ratio >= 0.85 && !api.load().read.includes(num)) {
      api.markRead(num);
      syncBtn();
    }
  }
  window.addEventListener('scroll', () => {
    if (scrollTimer) return;
    scrollTimer = setTimeout(() => {
      scrollTimer = null;
      checkAutoRead();
    }, 250);
  }, { passive: true });

  syncBtn();
})();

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
    return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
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
    const terms = q.toLowerCase().split(/\s+/).filter(Boolean);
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
