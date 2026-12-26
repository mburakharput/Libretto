// Kitap Takip Frontend (Theme + Narrow/Compact/Wide + Cover Lightbox)
const state = {
  series: [],
  books: [],
  currentView: localStorage.getItem('kt_last_view') || 'all', // 'all' | 'owned' | 'reading' | 'read' | 'wishlist' | 'new' | 'series'
  selectedSeriesId: Number(localStorage.getItem('kt_last_series_id')) || null,
  selectedBookId: null,
  displayMode: localStorage.getItem('kt_display_mode') || 'table', // 'table' | 'grid'
  layoutMode: localStorage.getItem('kt_layout') || 'wide', // 'narrow' | 'compact' | 'wide'
  theme: localStorage.getItem('kt_theme') || 'dark', // 'dark' | 'light'
  expandedPublishers: {},
  pollTimer: null,
};

const PUBLISHER_DOMAINS = [
  { match: ['iş bankası', 'is bankasi', 'iskultur'], domain: 'iskultur.com.tr', abbr: 'İŞ', color: 'bg-blue-700' },
  { match: ['yapı kredi', 'yapi kredi', 'yky'], domain: 'yapikrediyayinlari.com.tr', abbr: 'YKY', color: 'bg-sky-700' },
  { match: ['iletişim', 'iletisim'], domain: 'iletisim.com.tr', abbr: 'İL', color: 'bg-red-700' },
  { match: ['ithaki'], domain: 'ithakiyayingrubu.com', abbr: 'İT', color: 'bg-violet-700' },
  { match: ['can yayın', 'can yayin'], domain: 'canyayinlari.com', abbr: 'CAN', color: 'bg-rose-600' },
  { match: ['everest'], domain: 'everestyayinlari.com', abbr: 'EV', color: 'bg-amber-600' },
  { match: ['metis'], domain: 'metiskitap.com', abbr: 'MT', color: 'bg-teal-700' },
  { match: ['sel yayın', 'sel yayin'], domain: 'selyayincilik.com', abbr: 'SEL', color: 'bg-orange-600' },
  { match: ['doğan kitap', 'dogan kitap'], domain: 'dogankitap.com.tr', abbr: 'DK', color: 'bg-indigo-700' },
  { match: ['alfa'], domain: 'alfakitap.com', abbr: 'AF', color: 'bg-emerald-700' },
  { match: ['ayrıntı', 'ayrinti'], domain: 'ayrintiyayingrubu.com', abbr: 'AY', color: 'bg-fuchsia-700' },
  { match: ['pegasus'], domain: 'pegasusyayinlari.com', abbr: 'PG', color: 'bg-cyan-700' },
  { match: ['kronik'], domain: 'kronikkitap.com', abbr: 'KR', color: 'bg-stone-700' },
  { match: ['jaguar'], domain: 'jaguarkitap.com', abbr: 'JG', color: 'bg-yellow-700' },
  { match: ['yordam'], domain: 'yordamkitap.com', abbr: 'YR', color: 'bg-red-800' },
  { match: ['timaş', 'timas'], domain: 'timas.com.tr', abbr: 'TM', color: 'bg-teal-600' },
  { match: ['ketebe'], domain: 'ketebe.com', abbr: 'KT', color: 'bg-amber-700' },
  { match: ['ötüken', 'otuken'], domain: 'otuken.com.tr', abbr: 'ÖT', color: 'bg-red-900' },
];

function getPublisherBrand(publisherName, sampleUrl = '') {
  const low = (publisherName || '').toLocaleLowerCase('tr-TR');
  for (const p of PUBLISHER_DOMAINS) {
    if (p.match.some((m) => low.includes(m))) {
      return {
        logoUrl: `/api/publisher-logo?domain=${encodeURIComponent(p.domain)}`,
        abbr: p.abbr,
        color: p.color,
      };
    }
  }
  // Try extracting domain from sample source_url if it's a publisher site
  let domain = '';
  try {
    if (sampleUrl && sampleUrl.startsWith('http')) {
      const host = new URL(sampleUrl).hostname.replace(/^www\./, '');
      if (!host.includes('kitapyurdu') && !host.includes('bkmkitap') && !host.includes('kitapambari')) {
        domain = host;
      }
    }
  } catch {}
  const words = (publisherName || 'DY').trim().split(/\s+/);
  const abbr = words.length >= 2 ? (words[0][0] + words[1][0]).toUpperCase() : (publisherName || 'DY').slice(0, 2).toUpperCase();
  return {
    logoUrl: domain ? `/api/publisher-logo?domain=${encodeURIComponent(domain)}` : '',
    abbr,
    color: 'bg-slate-600',
  };
}

function renderPublisherLogo(publisherName, sampleUrl = '') {
  const brand = getPublisherBrand(publisherName, sampleUrl);
  const fallback = `<span class="w-5 h-5 rounded-md ${brand.color} text-white text-[9px] font-bold flex items-center justify-center shrink-0 shadow-sm">${esc(brand.abbr)}</span>`;
  if (!brand.logoUrl) return fallback;
  return `
    <span class="w-5 h-5 rounded-md bg-white border border-slate-200 dark:border-slate-700 flex items-center justify-center overflow-hidden shrink-0 shadow-sm p-0.5">
      <img
        src="${esc(brand.logoUrl)}"
        alt="${esc(publisherName)}"
        class="w-full h-full object-contain"
        onerror="this.parentElement.outerHTML='${fallback.replace(/'/g, "\\'").replace(/"/g, '&quot;')}'"
      />
    </span>
  `;
}

function togglePublisherGroup(pubKey) {
  state.expandedPublishers[pubKey] = !state.expandedPublishers[pubKey];
  renderSidebar();
}

const STATUS_LABELS = {
  unread: { text: 'Okunmadı', cls: 'bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400' },
  reading: { text: 'Okunuyor', cls: 'bg-amber-500/20 text-amber-700 dark:text-amber-300' },
  read: { text: 'Okundu', cls: 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300' },
  wishlist: { text: 'İstek', cls: 'bg-violet-500/20 text-violet-700 dark:text-violet-300' },
};

function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// --- THEME ---
function applyTheme(theme) {
  state.theme = theme;
  localStorage.setItem('kt_theme', theme);
  document.documentElement.classList.toggle('dark', theme === 'dark');
  const btn = document.getElementById('btn-theme-toggle');
  if (btn) {
    btn.textContent = theme === 'dark' ? '☀️ Açık' : '🌙 Koyu';
  }
}

function toggleTheme() {
  applyTheme(state.theme === 'dark' ? 'light' : 'dark');
}

// --- LAYOUT MODE (Dar / Kompakt / Geniş) ---
function isOverlayLayout() {
  return state.layoutMode === 'narrow' || window.innerWidth <= 900;
}

let _programmaticResizeUntil = 0;

function setLayoutMode(mode, resizeWindow = true) {
  state.layoutMode = mode;
  localStorage.setItem('kt_layout', mode);
  document.body.setAttribute('data-layout', mode);
  ['narrow', 'compact', 'wide'].forEach((m) => {
    const el = document.getElementById(`layout-${m}`);
    if (!el) return;
    el.className =
      m === mode
        ? 'px-2 py-1.5 bg-brand-600 text-white font-medium transition'
        : 'px-2 py-1.5 text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white transition';
  });
  closeSidebarDrawer();
  updateDetailBackdrop();
  if (state.displayMode === 'grid') renderBooks();

  if (resizeWindow) {
    _programmaticResizeUntil = Date.now() + 600;
    const presets = { narrow: [840, 640], compact: [1080, 740], wide: [1380, 880] };
    const [w, h] = presets[mode] || [1380, 880];
    try { window.resizeTo(w, h); } catch {}
    api('/api/window/resize', { method: 'POST', body: JSON.stringify({ mode }) }).catch(() => {});
  }
}

function toggleSidebarDrawer() {
  const sb = document.getElementById('app-sidebar');
  const bd = document.getElementById('sidebar-backdrop');
  const open = sb.classList.toggle('sidebar-open');
  bd.classList.toggle('hidden', !open);
}

function closeSidebarDrawer() {
  const sb = document.getElementById('app-sidebar');
  const bd = document.getElementById('sidebar-backdrop');
  sb.classList.remove('sidebar-open');
  bd.classList.add('hidden');
}

function updateDetailBackdrop() {
  const drawer = document.getElementById('detail-drawer');
  const bd = document.getElementById('detail-backdrop');
  const show = !drawer.classList.contains('hidden') && isOverlayLayout();
  bd.classList.toggle('hidden', !show);
}

let _resizeAdaptTimer = null;
window.addEventListener('resize', () => {
  updateDetailBackdrop();
  if (Date.now() < _programmaticResizeUntil) return;
  clearTimeout(_resizeAdaptTimer);
  _resizeAdaptTimer = setTimeout(() => {
    const w = window.outerWidth || window.innerWidth;
    const targetMode = w >= 1220 ? 'wide' : w >= 940 ? 'compact' : 'narrow';
    if (targetMode !== state.layoutMode) {
      setLayoutMode(targetMode, false);
    }
    // Persist latest manual window size / maximized state
    api('/api/window/save-state', { method: 'POST' }).catch(() => {});
  }, 200);
});

window.addEventListener('beforeunload', () => {
  try {
    navigator.sendBeacon('/api/window/save-state');
  } catch {}
});

// --- COVER LIGHTBOX ---
function openCoverLightbox(src, title, publisher) {
  if (!src) return;
  const lb = document.getElementById('cover-lightbox');
  document.getElementById('lightbox-img').src = src;
  document.getElementById('lightbox-caption').textContent = publisher ? `${title} — ${publisher}` : title;
  lb.classList.remove('hidden');
}

function closeCoverLightbox() {
  document.getElementById('cover-lightbox').classList.add('hidden');
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const lb = document.getElementById('cover-lightbox');
    if (!lb.classList.contains('hidden')) {
      closeCoverLightbox();
      return;
    }
    if (!document.getElementById('series-modal').classList.contains('hidden')) {
      closeAddSeriesModal();
      return;
    }
    if (!document.getElementById('logs-modal').classList.contains('hidden')) {
      closeLogsModal();
      return;
    }
    if (state.selectedBookId) {
      closeDetailDrawer();
    }
  }
});

// --- TOAST & API ---
function showToast(msg, isError = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = `fixed bottom-5 right-5 z-[60] px-4 py-3 rounded-xl text-sm shadow-xl max-w-sm border ${
    isError
      ? 'bg-rose-950 border-rose-700 text-rose-100'
      : 'bg-slate-900 dark:bg-slate-800 border-slate-700 text-white'
  }`;
  el.classList.remove('hidden');
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.add('hidden'), 4000);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (data.detail) detail = data.detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

function coverSrc(book) {
  if (book.cover_local) return `/covers/${encodeURIComponent(book.cover_local)}`;
  if (book.cover_url) return book.cover_url;
  return '';
}

async function refreshAll() {
  const [statsResp, seriesList] = await Promise.all([api('/api/stats'), api('/api/series')]);
  state.series = seriesList;
  state.lastStats = statsResp.stats;
  state.excelDir = statsResp.excel_dir || '';
  const st = statsResp.stats;
  document.getElementById('stat-total-books').textContent = st.total_books;
  document.getElementById('stat-owned-books').textContent = st.owned_books || 0;
  document.getElementById('stat-reading-books').textContent = st.reading_books || 0;
  document.getElementById('stat-read-books').textContent = st.read_books || 0;
  document.getElementById('stat-wishlist-books').textContent = st.wishlist_books || 0;
  document.getElementById('stat-new-books').textContent = st.new_books;
  document.getElementById('sidebarSubtitle').textContent = `${st.total_series} liste · ${st.owned_books} kitaplıkta`;

  renderSidebar();
  await loadBooks();

  if (statsResp.check_state && statsResp.check_state.running) {
    startPollingCheckStatus();
  }
}

function renderSidebar() {
  const activeEl = document.getElementById('active-series-list');
  const authorEl = document.getElementById('author-series-list');
  const staticEl = document.getElementById('static-series-list');

  const active = state.series.filter((s) => s.auto_update);
  const authorLists = state.series.filter((s) => !s.auto_update && s.adapter === 'author_list');
  const statics = state.series.filter((s) => !s.auto_update && s.adapter !== 'author_list');

  const renderItem = (s, isChild = false) => {
    const isSel = state.currentView === 'series' && state.selectedSeriesId === s.id;
    const pct = s.total_books > 0 ? Math.round(((s.owned_count || 0) / s.total_books) * 100) : 0;
    return `
      <button onclick="selectSeries(${s.id})" class="nav-btn ${isSel ? 'active' : ''} w-full text-left ${isChild ? 'px-2 py-1.5' : 'px-2.5 py-1.5'} rounded-lg transition">
        <div class="flex items-center justify-between gap-1.5">
          <span class="text-xs truncate">${esc(s.name)}</span>
          <div class="flex items-center gap-1 shrink-0">
            ${s.new_count > 0 ? `<span class="text-[10px] px-1.5 py-0.5 rounded-full bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 font-semibold">+${s.new_count}</span>` : ''}
            <span class="text-[11px] text-slate-400 dark:text-slate-500 tabular-nums">${s.total_books}</span>
          </div>
        </div>
        ${pct > 0 ? `
          <div class="mt-1 h-[3px] rounded-full bg-slate-200/80 dark:bg-slate-800 overflow-hidden">
            <div class="h-full bg-brand-500 rounded-full" style="width:${pct}%"></div>
          </div>
        ` : ''}
      </button>
    `;
  };

  // Group active series by publisher inside clean separated cards with tree guide lines
  if (active.length) {
    const groups = new Map();
    for (const s of active) {
      const pub = (s.publisher || 'Diğer Yayınevleri').trim();
      if (!groups.has(pub)) groups.set(pub, []);
      groups.get(pub).push(s);
    }

    let html = '';
    for (const [pub, items] of groups.entries()) {
      const pubKey = pub;
      const collapsed = !state.expandedPublishers[pubKey];
      const sampleUrl = items.find((i) => i.source_url)?.source_url || '';
      const groupNew = items.reduce((acc, x) => acc + (x.new_count || 0), 0);
      html += `
        <div class="mb-2 rounded-xl bg-slate-50/80 dark:bg-slate-800/35 border border-slate-200/75 dark:border-slate-800/80 p-1">
          <button
            onclick="togglePublisherGroup('${esc(pubKey).replace(/'/g, "\\'")}')"
            class="w-full flex items-center justify-between gap-2 px-1.5 py-1.5 rounded-lg hover:bg-white/80 dark:hover:bg-slate-800/70 transition text-left"
          >
            <div class="flex items-center gap-2 min-w-0">
              ${renderPublisherLogo(pub, sampleUrl)}
              <span class="text-xs font-semibold text-slate-800 dark:text-slate-100 truncate" title="${esc(pub)}">${esc(pub)}</span>
            </div>
            <div class="flex items-center gap-1.5 shrink-0">
              ${groupNew > 0 ? `<span class="text-[10px] px-1.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 font-semibold">+${groupNew}</span>` : ''}
              <span class="text-[10px] text-slate-400">${collapsed ? '▸' : '▾'}</span>
            </div>
          </button>
          ${collapsed ? '' : `
            <div class="mt-1 ml-3 pl-2 border-l-2 border-slate-200 dark:border-slate-700/80 space-y-0.5">
              ${items.map((s) => renderItem(s, true)).join('')}
            </div>
          `}
        </div>
      `;
    }
    activeEl.innerHTML = html;
  } else {
    activeEl.innerHTML = '<p class="text-xs text-slate-500 px-2">Henüz otomatik dizi yok.</p>';
  }

  if (authorEl) {
    authorEl.innerHTML = authorLists.length
      ? authorLists.map((s) => renderItem(s, false)).join('')
      : '<p class="text-xs text-slate-500 px-2">Yazar listesi yok.</p>';
  }

  staticEl.innerHTML = statics.length
    ? statics.map((s) => renderItem(s, false)).join('')
    : '<p class="text-xs text-slate-500 px-2">Sabit liste yok.</p>';

  ['all', 'owned', 'reading', 'read', 'wishlist', 'new'].forEach((v) => {
    const el = document.getElementById(`nav-${v}`);
    if (el) el.classList.toggle('active', state.currentView === v);
  });
}

function selectView(view) {
  state.currentView = view;
  state.selectedSeriesId = null;
  localStorage.setItem('kt_last_view', view);
  localStorage.removeItem('kt_last_series_id');
  const edSel = document.getElementById('filter-edition');
  if (edSel) edSel.value = '';
  closeSidebarDrawer();
  renderSidebar();
  updateHeader();
  loadBooks();
}

function selectSeries(id) {
  state.currentView = 'series';
  state.selectedSeriesId = id;
  localStorage.setItem('kt_last_view', 'series');
  localStorage.setItem('kt_last_series_id', String(id));
  const s = state.series.find((x) => x.id === id);
  const edSel = document.getElementById('filter-edition');
  if (edSel && s) {
    const ef = s.edition_filter || 'paperback';
    edSel.value = ef === 'all' ? '' : ef;
  }
  closeSidebarDrawer();
  renderSidebar();
  updateHeader();
  loadBooks();
}

function updateHeader() {
  const titleEl = document.getElementById('view-title');
  const subEl = document.getElementById('view-subtitle');
  const badgeEl = document.getElementById('view-badge');
  const actionsEl = document.getElementById('series-actions');

  const viewHeaders = {
    all: ['Tüm Kitaplar', 'Kütüphanendeki tüm diziler ve sabit listeler'],
    owned: ['Kitaplığım', 'Elimde var olarak işaretlediğin tüm kitaplar'],
    reading: ['Okunuyor', 'Şu an okumakta olduğun kitaplar'],
    read: ['Okuduklarım', 'Okuduğun tüm kitaplar'],
    wishlist: ['İstek Listesi', 'Almak veya okumak istediğin kitaplar'],
  };

  if (viewHeaders[state.currentView]) {
    const [t, sub] = viewHeaders[state.currentView];
    titleEl.textContent = t;
    subEl.textContent = sub;
    badgeEl.classList.add('hidden');
    actionsEl.innerHTML = '';
  } else if (state.currentView === 'new') {
    titleEl.textContent = 'Yeni Çıkanlar';
    subEl.textContent = 'Otomatik kontrolde tespit edilen yeni kitaplar';
    badgeEl.classList.add('hidden');
    actionsEl.innerHTML = `
      <button onclick="clearNewBadges()" class="px-3 py-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs transition">
        ✓ Tümünü Görüldü İşaretle
      </button>
    `;
  } else {
    const s = state.series.find((x) => x.id === state.selectedSeriesId);
    if (!s) return;
    titleEl.textContent = s.name;
    const parts = [];
    if (s.publisher) parts.push(s.publisher);
    parts.push(`${s.total_books} kitap`);
    parts.push(`${s.owned_count || 0} kitaplıkta`);
    parts.push(`${s.read_count || 0} okundu`);
    if (s.last_checked_at) parts.push(`Son kontrol: ${s.last_checked_at.replace('T', ' ')}`);
    subEl.textContent = parts.join(' · ');

    if (s.auto_update) {
      badgeEl.textContent = `Otomatik (${s.adapter})`;
      badgeEl.className = 'text-xs px-2 py-0.5 rounded-full bg-brand-500/15 text-brand-700 dark:text-brand-300';
    } else if (s.adapter === 'author_list') {
      badgeEl.textContent = '✍️ Yazar Listesi';
      badgeEl.className = 'text-xs px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-700 dark:text-violet-300';
    } else {
      badgeEl.textContent = 'Sabit Liste';
      badgeEl.className = 'text-xs px-2 py-0.5 rounded-full bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400';
    }

    let btns = '';
    if (s.source_url) {
      const ef = s.edition_filter || 'paperback';
      const pbCnt = s.paperback_count || 0;
      const hcCnt = s.hardcover_count || 0;
      const skCnt = s.sert_kapak_count || 0;
      const pill = (val, label, cnt) => `
        <button
          onclick="setSeriesEdition(${s.id}, '${val}')"
          class="px-2 py-1 text-[11px] transition flex items-center gap-1 ${ef === val ? 'bg-brand-600 text-white font-medium' : cnt === 0 && val !== 'all' ? 'text-slate-400/60 dark:text-slate-600 hover:text-slate-700 dark:hover:text-slate-300' : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}"
        ><span>${label}</span>${cnt !== null ? `<span class="text-[10px] opacity-75">(${cnt})</span>` : ''}</button>
      `;
      btns += `
        <div class="flex rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden bg-slate-100 dark:bg-slate-900" title="Bu dizide hangi kapak türü gösterilsin?">
          ${pill('paperback', 'Karton', pbCnt)}
          ${pill('hardcover', 'Ciltli', hcCnt)}
          ${pill('sert_kapak', 'Sert Kapak', skCnt)}
          ${pill('all', 'Tümü', s.total_books)}
        </div>
        <button onclick="checkSingleSeries(${s.id})" id="btn-check-one" class="px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-xs font-medium transition">
          🔄 Kontrol Et
        </button>
        <button onclick="exportSeriesToExcel(${s.id})" title="Kitaplık ve okuma durumlarını yedek alarak Excel'e işle" class="px-2.5 py-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs transition">
          📤 Excel'e İşle
        </button>
        <a href="${esc(s.source_url)}" target="_blank" class="px-2.5 py-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs transition">
          ↗ Kaynak
        </a>
      `;
    }
    if (s.new_count > 0) {
      btns += `
        <button onclick="clearNewBadges(${s.id})" class="px-2.5 py-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-700 dark:text-emerald-300 text-xs transition">
          ✓ Yeni Temizle
        </button>
      `;
    }
    actionsEl.innerHTML = btns;
  }
}

let searchTimeout = null;
function debouncedLoadBooks() {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(loadBooks, 180);
}

function setDisplayMode(mode) {
  state.displayMode = mode;
  localStorage.setItem('kt_display_mode', mode);
  document.getElementById('mode-table').className = `px-2.5 py-1.5 text-xs ${mode === 'table' ? 'bg-brand-600 text-white' : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}`;
  document.getElementById('mode-grid').className = `px-2.5 py-1.5 text-xs ${mode === 'grid' ? 'bg-brand-600 text-white' : 'text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'}`;
  renderBooks();
}

async function loadBooks() {
  const params = new URLSearchParams();
  if (state.currentView === 'series' && state.selectedSeriesId) {
    params.set('series_id', state.selectedSeriesId);
  }
  if (state.currentView === 'new') {
    params.set('only_new', 'true');
  } else if (state.currentView === 'owned') {
    params.set('owned', '1');
  } else if (['reading', 'read', 'wishlist'].includes(state.currentView)) {
    params.set('status', state.currentView);
  }
  const q = document.getElementById('search-input').value.trim();
  if (q) params.set('q', q);
  const owned = document.getElementById('filter-owned').value;
  if (owned !== '') params.set('owned', owned);
  const status = document.getElementById('filter-status').value;
  if (status) params.set('status', status);
  const edition = document.getElementById('filter-edition')?.value || '';
  if (edition) params.set('edition', edition);

  state.books = await api(`/api/books?${params.toString()}`);
  renderBooks();
}

const PAGE_CHUNK = 150;
let _renderedCount = 0;

function _renderTableRow(b, showSeriesCol, showStatusCol) {
  const st = STATUS_LABELS[b.read_status] || STATUS_LABELS.unread;
  const sel = state.selectedBookId === b.id ? 'selected' : '';
  return `
    <tr onclick="openBookDetail(${b.id})" class="book-row ${sel} cursor-pointer">
      <td class="py-2.5 px-3 text-xs text-slate-400 dark:text-slate-500 font-mono">${b.order_no || '-'}</td>
      <td class="py-2.5 px-3">
        <div class="flex items-center gap-2">
          <span class="font-medium text-slate-900 dark:text-slate-100">${esc(b.title)}</span>
          ${b.is_new ? '<span class="text-[10px] px-1.5 py-0.5 rounded-full bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 font-semibold">YENİ</span>' : ''}
        </div>
      </td>
      <td class="py-2.5 px-3 text-slate-600 dark:text-slate-300 text-xs">${esc(b.author || '-')}</td>
      ${showSeriesCol ? `<td class="py-2.5 px-3 text-slate-500 dark:text-slate-400 text-xs">${esc(b.series_name)}</td>` : ''}
      <td class="py-2.5 px-3 text-center" onclick="event.stopPropagation()">
        <button onclick="toggleOwned(${b.id}, ${b.owned ? 0 : 1})" class="px-2 py-0.5 rounded text-xs transition ${b.owned ? 'bg-brand-600/15 text-brand-700 dark:text-brand-200 border border-brand-500/40' : 'bg-slate-100 dark:bg-slate-800/70 text-slate-500 hover:text-slate-800 dark:hover:text-slate-300'}">
          ${b.owned ? '✓ Var' : '+ Ekle'}
        </button>
      </td>
      ${showStatusCol ? `<td class="py-2.5 px-3"><span class="text-[11px] px-2 py-0.5 rounded-full ${st.cls}">${st.text}</span></td>` : ''}
    </tr>
  `;
}

function _renderGridCard(b) {
  const src = coverSrc(b);
  const st = STATUS_LABELS[b.read_status] || STATUS_LABELS.unread;
  return `
    <div onclick="openBookDetail(${b.id})" class="group cursor-pointer bg-white dark:bg-slate-900/80 border ${state.selectedBookId === b.id ? 'border-brand-500 ring-1 ring-brand-500/40' : 'border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700'} rounded-xl overflow-hidden flex flex-col transition shadow-sm">
      <div class="aspect-[2/3] bg-slate-100 dark:bg-slate-800/80 relative overflow-hidden flex items-center justify-center">
        ${src
          ? `<img src="${esc(src)}" alt="${esc(b.title)}" loading="lazy" class="w-full h-full object-cover group-hover:scale-105 transition duration-300" />`
          : `<div class="p-3 text-center"><div class="text-2xl mb-1 opacity-40">📘</div><div class="text-[11px] text-slate-500 dark:text-slate-400 line-clamp-3">${esc(b.title)}</div></div>`
        }
        ${b.is_new ? '<span class="absolute top-2 left-2 text-[10px] px-1.5 py-0.5 rounded bg-emerald-500 text-slate-950 font-bold shadow">YENİ</span>' : ''}
        ${b.owned ? '<span class="absolute top-2 right-2 text-[10px] px-1.5 py-0.5 rounded bg-brand-600 text-white font-semibold shadow">✓</span>' : ''}
      </div>
      <div class="p-2.5 flex-1 flex flex-col justify-between">
        <div>
          <div class="text-xs font-medium text-slate-900 dark:text-slate-100 line-clamp-2">${esc(b.title)}</div>
          <div class="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-0.5">${esc(b.author || '')}</div>
        </div>
        <div class="mt-2 flex items-center justify-between">
          <span class="text-[10px] text-slate-400 dark:text-slate-500">#${b.order_no || '-'}</span>
          <span class="text-[10px] px-1.5 py-0.5 rounded ${st.cls}">${st.text}</span>
        </div>
      </div>
    </div>
  `;
}

function appendMoreBooks() {
  if (_renderedCount >= state.books.length) return;
  const nextSlice = state.books.slice(_renderedCount, _renderedCount + PAGE_CHUNK);
  _renderedCount += nextSlice.length;
  if (state.displayMode === 'grid') {
    const grid = document.getElementById('books-grid-inner');
    if (grid) grid.insertAdjacentHTML('beforeend', nextSlice.map(_renderGridCard).join(''));
  } else {
    const tbody = document.getElementById('books-tbody');
    const showSeriesCol = state.currentView !== 'series';
    if (tbody) tbody.insertAdjacentHTML('beforeend', nextSlice.map((b) => _renderTableRow(b, showSeriesCol, true)).join(''));
  }
  const moreBtn = document.getElementById('btn-load-more');
  if (moreBtn) {
    if (_renderedCount >= state.books.length) moreBtn.remove();
    else moreBtn.textContent = `Daha fazla göster (${_renderedCount} / ${state.books.length})`;
  }
}

function renderBooks() {
  const container = document.getElementById('books-container');
  if (!state.books.length) {
    container.innerHTML = `
      <div class="h-64 flex flex-col items-center justify-center text-slate-400 dark:text-slate-500">
        <div class="text-4xl mb-2">📚</div>
        <p class="text-sm">Gösterilecek kitap bulunamadı.</p>
      </div>
    `;
    return;
  }

  const currentSeries = state.currentView === 'series' ? state.series.find((x) => x.id === state.selectedSeriesId) : null;
  if (currentSeries && currentSeries.adapter === 'author_list' && state.displayMode === 'table') {
    // Dedicated Author-Grouped View!
    const groups = new Map();
    for (const b of state.books) {
      const a = b.author || 'Bilinmeyen Yazar';
      if (!groups.has(a)) {
        let meta = {};
        try { meta = (JSON.parse(b.extra_info || '{}').author_meta) || {}; } catch {}
        groups.set(a, { author: a, meta, books: [] });
      }
      groups.get(a).books.push(b);
    }

    container.innerHTML = `
      <div class="space-y-3">
        ${Array.from(groups.values()).map((g) => {
          const m = g.meta || {};
          const subParts = [m.country, m.language, m.lifespan, m.movement].filter(Boolean);
          const ownedCnt = g.books.filter((x) => x.owned).length;
          return `
            <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50 overflow-hidden shadow-sm">
              <div class="px-4 py-2.5 bg-slate-50 dark:bg-slate-900/90 border-b border-slate-200/80 dark:border-slate-800 flex items-center justify-between gap-3">
                <div class="flex items-center gap-2.5 min-w-0">
                  <span class="text-xs font-mono text-slate-400 w-6">#${m.author_no || '-'}</span>
                  <div class="min-w-0">
                    <div class="font-semibold text-sm text-slate-900 dark:text-slate-100 truncate">✍️ ${esc(g.author)}</div>
                    ${subParts.length ? `<div class="text-[11px] text-slate-500 dark:text-slate-400 truncate">${esc(subParts.join(' · '))}</div>` : ''}
                  </div>
                </div>
                <div class="flex items-center gap-2 shrink-0 text-[11px]">
                  <span class="px-2 py-0.5 rounded-full bg-brand-500/10 text-brand-700 dark:text-brand-300 font-medium">${g.books.length} eser</span>
                  <span class="text-slate-400">${ownedCnt}/${g.books.length} kitaplıkta</span>
                </div>
              </div>
              <div class="divide-y divide-slate-100 dark:divide-slate-800/60">
                ${g.books.map((b) => {
                  const st = STATUS_LABELS[b.read_status] || STATUS_LABELS.unread;
                  let isKey = false;
                  try { isKey = Boolean(JSON.parse(b.extra_info || '{}').author_meta?.is_key_work); } catch {}
                  const sel = state.selectedBookId === b.id ? 'selected' : '';
                  return `
                    <div onclick="openBookDetail(${b.id})" class="book-row ${sel} px-4 py-2 flex items-center justify-between gap-3 cursor-pointer">
                      <div class="flex items-center gap-2 min-w-0">
                        <span class="text-xs font-medium text-slate-800 dark:text-slate-100 truncate">${esc(b.title)}</span>
                        ${isKey ? '<span class="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-700 dark:text-amber-300 font-medium shrink-0">★ Öne Çıkan</span>' : ''}
                      </div>
                      <div class="flex items-center gap-2 shrink-0" onclick="event.stopPropagation()">
                        <button onclick="toggleOwned(${b.id}, ${b.owned ? 0 : 1})" class="px-2 py-0.5 rounded text-[11px] transition ${b.owned ? 'bg-brand-600/15 text-brand-700 dark:text-brand-200 border border-brand-500/40' : 'bg-slate-100 dark:bg-slate-800 text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'}">
                          ${b.owned ? '✓ Var' : '+ Ekle'}
                        </button>
                        <span class="text-[10px] px-2 py-0.5 rounded-full ${st.cls}">${st.text}</span>
                      </div>
                    </div>
                  `;
                }).join('')}
              </div>
            </div>
          `;
        }).join('')}
      </div>
    `;
    return;
  }

  const firstSlice = state.books.slice(0, PAGE_CHUNK);
  _renderedCount = firstSlice.length;
  const loadMoreHtml =
    state.books.length > _renderedCount
      ? `<div class="py-4 text-center"><button id="btn-load-more" onclick="appendMoreBooks()" class="px-4 py-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs font-medium transition">Daha fazla göster (${_renderedCount} / ${state.books.length})</button></div>`
      : '';

  if (state.displayMode === 'grid') {
    const gridCols =
      state.layoutMode === 'compact'
        ? 'grid-cols-3 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6 xl:grid-cols-7 gap-3'
        : state.layoutMode === 'narrow'
        ? 'grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3'
        : 'grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4';

    container.innerHTML = `<div id="books-grid-inner" class="grid ${gridCols}">${firstSlice.map(_renderGridCard).join('')}</div>${loadMoreHtml}`;
  } else {
    const showSeriesCol = state.currentView !== 'series';
    container.innerHTML = `
      <div class="border border-slate-200 dark:border-slate-800/80 rounded-xl overflow-hidden bg-white dark:bg-slate-900/40 shadow-sm">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="border-b border-slate-200 dark:border-slate-800 text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400 bg-slate-100/80 dark:bg-slate-900/80">
              <th class="py-2.5 px-3 w-11">#</th>
              <th class="py-2.5 px-3">Kitap Adı</th>
              <th class="py-2.5 px-3">Yazar</th>
              ${showSeriesCol ? '<th class="py-2.5 px-3">Dizi / Liste</th>' : ''}
              <th class="py-2.5 px-3 w-20 text-center">Kitaplık</th>
              <th class="py-2.5 px-3 w-24">Durum</th>
            </tr>
          </thead>
          <tbody id="books-tbody" class="divide-y divide-slate-200/70 dark:divide-slate-800/50 text-sm">
            ${firstSlice.map((b) => _renderTableRow(b, showSeriesCol, true)).join('')}
          </tbody>
        </table>
      </div>
      ${loadMoreHtml}
    `;
  }

  // Auto-load next chunk smoothly as user scrolls near bottom
  container.onscroll = () => {
    if (_renderedCount < state.books.length && container.scrollTop + container.clientHeight >= container.scrollHeight - 350) {
      appendMoreBooks();
    }
  };
}

async function openBookDetail(bookId) {
  state.selectedBookId = bookId;
  renderBooks();

  const drawer = document.getElementById('detail-drawer');
  drawer.classList.remove('hidden');
  updateDetailBackdrop();

  const book = await api(`/api/books/${bookId}`);
  renderBookDetail(book, !book.details_fetched_at);

  if (!book.details_fetched_at) {
    try {
      const enriched = await api(`/api/books/${bookId}/fetch-details`, { method: 'POST' });
      if (state.selectedBookId === bookId) {
        renderBookDetail(enriched, false);
      }
      const idx = state.books.findIndex((x) => x.id === bookId);
      if (idx >= 0) state.books[idx] = { ...state.books[idx], ...enriched };
      if (state.displayMode === 'grid') renderBooks();
    } catch (e) {
      if (state.selectedBookId === bookId) renderBookDetail(book, false);
    }
  }
}

function renderBookDetail(b, isLoadingDetails = false) {
  const body = document.getElementById('detail-body');
  const src = coverSrc(b);
  const pubDisplay = b.publisher || b.series_publisher || '';
  const stars = [1, 2, 3, 4, 5]
    .map((n) => `<button onclick="setBookField(${b.id}, {rating: ${n === b.rating ? 0 : n}})" class="text-lg ${n <= (b.rating || 0) ? 'text-amber-400' : 'text-slate-300 dark:text-slate-700 hover:text-amber-400'}">★</button>`)
    .join('');

  body.innerHTML = `
    <div class="flex gap-4">
      <div
        ${src ? `onclick="openCoverLightbox('${esc(src)}', '${esc(b.title).replace(/'/g, "\\'")}', '${esc(pubDisplay).replace(/'/g, "\\'")}')" title="Kapağı büyütmek için tıklayın"` : ''}
        class="group relative w-28 shrink-0 aspect-[2/3] rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 overflow-hidden flex items-center justify-center shadow-lg ${src ? 'cursor-zoom-in' : ''}"
      >
        ${src
          ? `<img src="${esc(src)}" alt="${esc(b.title)}" class="w-full h-full object-cover group-hover:scale-105 transition duration-200" />
             <div class="absolute inset-0 bg-black/0 group-hover:bg-black/30 transition flex items-center justify-center">
               <span class="opacity-0 group-hover:opacity-100 text-[11px] bg-black/70 text-white px-2 py-0.5 rounded-full transition">🔍 Büyüt</span>
             </div>`
          : `<div class="text-center p-2"><div class="text-3xl opacity-40">📘</div><div class="text-[10px] text-slate-500 mt-1">${isLoadingDetails ? 'Kapak aranıyor...' : 'Kapak yok'}</div></div>`
        }
      </div>
      <div class="min-w-0 flex-1">
        <div class="text-[11px] text-brand-600 dark:text-brand-400 font-medium">${esc(b.series_name)} ${b.order_no ? `#${b.order_no}` : ''}</div>
        <h3 class="font-bold text-base leading-snug mt-0.5">${esc(b.title)}</h3>
        <p class="text-sm text-slate-700 dark:text-slate-300 mt-1">${esc(b.author || 'Yazar belirtilmemiş')}</p>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">${esc(pubDisplay)}</p>
        <div class="mt-2 flex items-center gap-0.5">${stars}</div>
      </div>
    </div>

    ${isLoadingDetails ? `
      <div class="flex items-center gap-2 text-xs text-brand-700 dark:text-brand-300 bg-brand-500/10 border border-brand-500/20 rounded-lg px-3 py-2">
        <div class="w-3.5 h-3.5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin"></div>
        <span>${pubDisplay ? `${esc(pubDisplay)} baskısı aranıyor...` : 'Kapak ve kitap bilgileri çekiliyor...'}</span>
      </div>
    ` : ''}

    <!-- Personal Tracking Controls -->
    <div class="grid grid-cols-2 gap-2.5 bg-slate-100/80 dark:bg-slate-950/60 p-3 rounded-xl border border-slate-200 dark:border-slate-800">
      <button onclick="toggleOwned(${b.id}, ${b.owned ? 0 : 1})" class="py-2 px-3 rounded-lg text-xs font-medium transition ${b.owned ? 'bg-brand-600 text-white' : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700'}">
        ${b.owned ? '✓ Kitaplığımda Var' : '+ Kitaplığıma Ekle'}
      </button>
      <select onchange="setBookField(${b.id}, {read_status: this.value})" class="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg px-2.5 py-2 text-xs text-slate-800 dark:text-slate-100">
        <option value="unread" ${b.read_status === 'unread' ? 'selected' : ''}>⏳ Okunmadı</option>
        <option value="reading" ${b.read_status === 'reading' ? 'selected' : ''}>📖 Okunuyor</option>
        <option value="read" ${b.read_status === 'read' ? 'selected' : ''}>✅ Okundu</option>
        <option value="wishlist" ${b.read_status === 'wishlist' ? 'selected' : ''}>⭐ İstek Listesi</option>
      </select>
    </div>

    <!-- Metadata Grid -->
    <div class="grid grid-cols-2 gap-2 text-xs">
      <div class="bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800/80 rounded-lg p-2.5">
        <div class="text-slate-500 text-[10px] uppercase">Çevirmen</div>
        <div class="text-slate-800 dark:text-slate-200 mt-0.5 truncate" title="${esc(b.translator || '-')}">${esc(b.translator || '-')}</div>
      </div>
      <div class="bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800/80 rounded-lg p-2.5">
        <div class="text-slate-500 text-[10px] uppercase">Sayfa Sayısı</div>
        <div class="text-slate-800 dark:text-slate-200 mt-0.5">${esc(b.pages || '-')}</div>
      </div>
      <div class="bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800/80 rounded-lg p-2.5">
        <div class="text-slate-500 text-[10px] uppercase">Yayın Yılı</div>
        <div class="text-slate-800 dark:text-slate-200 mt-0.5">${esc(b.pub_year || '-')}</div>
      </div>
      <div class="bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800/80 rounded-lg p-2.5">
        <div class="text-slate-500 text-[10px] uppercase">ISBN</div>
        <div class="text-slate-800 dark:text-slate-200 mt-0.5 font-mono text-[11px]">${esc(b.isbn || '-')}</div>
      </div>
    </div>

    <!-- Static List: Current Print Status & Publishers -->
    ${(() => {
      if (!b.series_is_static && !b.extra_info) return '';
      let ed = null;
      try { ed = b.extra_info ? JSON.parse(b.extra_info) : null; } catch {}
      if (!ed) {
        return b.series_is_static ? `
          <div class="bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 text-xs">
            <div class="font-semibold text-slate-700 dark:text-slate-300 mb-1">Güncel Basım Durumu & Yayınevleri</div>
            <div class="text-slate-500">${isLoadingDetails ? 'Güncel yayınevleri ve baskı durumu taranıyor...' : 'Bilgi henüz çekilmedi. "Bilgileri Yenile" ile kontrol edebilirsin.'}</div>
          </div>
        ` : '';
      }
      const badgeCls = ed.has_in_print
        ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
        : 'bg-amber-500/15 text-amber-700 dark:text-amber-300';
      const pubsHtml = (ed.publishers || []).length
        ? ed.publishers.map((p) => {
            const stCls = p.in_print === true
              ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
              : p.in_print === false
              ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
              : 'bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400';
            const stText = p.in_print === true ? '✓ Baskıda' : p.in_print === false ? '✕ Tükenmiş' : (p.status || 'Katalog');
            return `
              <a href="${esc(p.url || '#')}" target="_blank" class="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-brand-500 transition">
                <span class="text-xs font-medium text-slate-800 dark:text-slate-200 truncate">${esc(p.publisher)}</span>
                <span class="text-[10px] px-1.5 py-0.5 rounded shrink-0 ${stCls}">${esc(stText)}</span>
              </a>
            `;
          }).join('')
        : '<div class="text-xs text-slate-500">Güncel yayınevi kaydı bulunamadı.</div>';
      const sourcesLine = (ed.sources && ed.sources.length)
        ? `<div class="text-[10px] text-slate-400 pt-1">Kaynaklar: ${esc(ed.sources.join(' · '))}</div>`
        : '';
      return `
        <div class="bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800 rounded-xl p-3 space-y-2">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-semibold text-slate-700 dark:text-slate-300">Güncel Basım & Yayınevleri</span>
            <span class="text-[10px] px-2 py-0.5 rounded-full font-medium ${badgeCls}">${esc(ed.print_status)}</span>
          </div>
          <div class="space-y-1.5">${pubsHtml}</div>
          ${sourcesLine}
        </div>
      `;
    })()}

    <!-- Synopsis -->
    <div>
      <div class="flex items-center justify-between mb-1.5">
        <span class="text-xs font-semibold text-slate-700 dark:text-slate-300">Kitap Özeti</span>
        <button onclick="refetchDetails(${b.id})" class="text-[11px] text-brand-600 dark:text-brand-400 hover:underline">↻ Bilgileri Yenile</button>
      </div>
      <p class="text-xs text-slate-700 dark:text-slate-300 leading-relaxed bg-slate-50 dark:bg-slate-950/40 border border-slate-200 dark:border-slate-800/70 rounded-xl p-3">
        ${b.description ? esc(b.description) : '<span class="text-slate-500">Özet bilgisi henüz bulunamadı. "Bilgileri Yenile" ile tekrar deneyebilirsin.</span>'}
      </p>
    </div>

    <!-- Tags -->
    <div>
      <label class="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">Etiketler (virgülle ayırın)</label>
      <div class="flex gap-2">
        <input
          type="text"
          id="book-tags-input"
          value="${esc(b.tags || '')}"
          placeholder="ör. klasik, favori, ödüllü"
          class="flex-1 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1.5 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-brand-500"
        />
        <button onclick="saveBookTags(${b.id})" class="px-3 py-1 rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs text-slate-800 dark:text-slate-200 shrink-0">
          Kaydet
        </button>
      </div>
    </div>

    <!-- Notes -->
    <div>
      <label class="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">Kişisel Notlarım</label>
      <textarea
        id="book-notes-input"
        rows="3"
        placeholder="Bu kitap hakkında notların..."
        class="w-full bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 rounded-xl p-2.5 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-brand-500"
      >${esc(b.notes || '')}</textarea>
      <button onclick="saveBookNotes(${b.id})" class="mt-1.5 px-3 py-1 rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs text-slate-800 dark:text-slate-200">
        💾 Notu Kaydet
      </button>
    </div>

    <!-- External Link -->
    ${b.source_url ? `
      <a href="${esc(b.source_url)}" target="_blank" class="block w-full text-center py-2 px-3 rounded-xl bg-slate-200/80 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-xs font-medium text-brand-700 dark:text-brand-300 transition">
        ↗ Yayınevi / Kitapyurdu Sayfasında Aç
      </a>
    ` : ''}
  `;
}

function closeDetailDrawer() {
  state.selectedBookId = null;
  document.getElementById('detail-drawer').classList.add('hidden');
  updateDetailBackdrop();
  renderBooks();
}

async function refetchDetails(bookId) {
  const b = await api(`/api/books/${bookId}`);
  renderBookDetail(b, true);
  try {
    const enriched = await api(`/api/books/${bookId}/fetch-details?force=true`, { method: 'POST' });
    renderBookDetail(enriched, false);
    showToast('Kitap bilgileri yayınevine göre güncellendi.');
  } catch (e) {
    showToast('Bilgiler çekilemedi: ' + e.message, true);
  }
}

async function toggleOwned(bookId, val) {
  await setBookField(bookId, { owned: val });
}

async function setBookField(bookId, patch) {
  const updated = await api(`/api/books/${bookId}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  });
  const idx = state.books.findIndex((x) => x.id === bookId);
  if (idx >= 0) state.books[idx] = { ...state.books[idx], ...updated };
  if (state.selectedBookId === bookId) renderBookDetail(updated, false);
  await refreshAll();
  updateHeader();
}

async function saveBookNotes(bookId) {
  const notes = document.getElementById('book-notes-input').value;
  await setBookField(bookId, { notes });
  showToast('Not kaydedildi.');
}

async function saveBookTags(bookId) {
  const tags = document.getElementById('book-tags-input').value.trim();
  await setBookField(bookId, { tags });
  showToast('Etiketler kaydedildi.');
}

function openAddBookModal() {
  const sel = document.getElementById('new-book-series');
  if (!sel) return;
  sel.innerHTML = state.series
    .map((s) => `<option value="${s.id}" ${state.selectedSeriesId === s.id ? 'selected' : ''}>${esc(s.name)}</option>`)
    .join('');
  document.getElementById('add-book-form').reset();
  if (state.selectedSeriesId) sel.value = String(state.selectedSeriesId);
  document.getElementById('book-modal').classList.remove('hidden');
}

function closeAddBookModal() {
  const m = document.getElementById('book-modal');
  if (m) m.classList.add('hidden');
}

async function submitAddBook(e) {
  e.preventDefault();
  const btn = document.getElementById('btn-submit-book');
  btn.disabled = true;
  try {
    const payload = {
      series_id: Number(document.getElementById('new-book-series').value),
      title: document.getElementById('new-book-title').value.trim(),
      author: document.getElementById('new-book-author').value.trim(),
      isbn: document.getElementById('new-book-isbn').value.trim(),
      tags: document.getElementById('new-book-tags').value.trim(),
      read_status: document.getElementById('new-book-status').value,
      owned: document.getElementById('new-book-owned').checked ? 1 : 0,
    };
    await api('/api/books', { method: 'POST', body: JSON.stringify(payload) });
    closeAddBookModal();
    showToast(`"${payload.title}" eklendi.`);
    await refreshAll();
    updateHeader();
  } catch (err) {
    showToast('Kitap eklenemedi: ' + err.message, true);
  } finally {
    btn.disabled = false;
  }
}

async function exportBackupNow() {
  try {
    const res = await api('/api/backup/export');
    showToast(`Yedek oluşturuldu: ${res.filename}`);
  } catch (e) {
    showToast('Yedekleme hatası: ' + e.message, true);
  }
}

async function syncDefaultSeries() {
  try {
    const res = await api('/api/series/sync-defaults', { method: 'POST' });
    showToast(
      res.added_count > 0
        ? `${res.added_count} yeni varsayılan dizi eklendi.`
        : 'Tüm varsayılan diziler zaten mevcut.'
    );
    await refreshAll();
    updateHeader();
  } catch (e) {
    showToast('Eşitleme hatası: ' + e.message, true);
  }
}

async function clearNewBadges(seriesId = null) {
  const url = seriesId ? `/api/books/clear-new?series_id=${seriesId}` : '/api/books/clear-new';
  await api(url, { method: 'POST' });
  showToast('Yeni kitap işaretleri temizlendi.');
  await refreshAll();
  updateHeader();
}

async function onToolbarEditionChange(val) {
  if (state.currentView === 'series' && state.selectedSeriesId) {
    await setSeriesEdition(state.selectedSeriesId, val || 'all');
  } else {
    await loadBooks();
  }
}

async function setSeriesEdition(seriesId, editionFilter) {
  await api(`/api/series/${seriesId}`, {
    method: 'PATCH',
    body: JSON.stringify({ edition_filter: editionFilter }),
  });
  const edSel = document.getElementById('filter-edition');
  if (edSel) {
    edSel.value = editionFilter === 'all' ? '' : editionFilter;
  }
  const labels = {
    paperback: 'Karton / Normal Kapak',
    hardcover: 'Sadece Ciltli',
    sert_kapak: 'Sadece Sert Kapak',
    all: 'Tümü',
  };
  await refreshAll();
  updateHeader();

  // If the selected cover type has no books loaded yet for this series, automatically fetch from source (without overwriting paperback Excel)
  const s = state.series.find((x) => x.id === seriesId);
  if (s && s.source_url && state.books.length === 0 && editionFilter !== 'all') {
    const container = document.getElementById('books-container');
    if (container) {
      container.innerHTML = `
        <div class="h-64 flex flex-col items-center justify-center text-slate-500 gap-3">
          <div class="w-7 h-7 border-2 border-brand-500 border-t-transparent rounded-full animate-spin"></div>
          <p class="text-sm font-medium">${esc(labels[editionFilter])} baskıları kaynaktan taranıyor...</p>
        </div>
      `;
    }
    try {
      const res = await api(`/api/series/${seriesId}/check?sync_excel=false`, { method: 'POST' });
      await refreshAll();
      updateHeader();
      showToast(
        res.new_count > 0
          ? `${labels[editionFilter]}: ${res.new_count} kitap bulundu ve listelendi.`
          : `Bu dizinin kaynağında "${labels[editionFilter]}" baskısı bulunamadı.`
      );
    } catch (e) {
      showToast('Tarama hatası: ' + e.message, true);
      renderBooks();
    }
  } else {
    showToast(`Liste güncellendi: ${labels[editionFilter] || editionFilter}`);
  }
}

async function checkSingleSeries(seriesId) {
  const btn = document.getElementById('btn-check-one');
  if (btn) {
    btn.disabled = true;
    btn.textContent = '⏳ Kontrol...';
  }
  try {
    const res = await api(`/api/series/${seriesId}/check`, { method: 'POST' });
    if (res.new_count > 0) {
      showToast(`${res.series_name}: ${res.new_count} yeni kitap eklendi!${res.excel_error ? ' (' + res.excel_error + ')' : ''}`);
    } else {
      showToast(`${res.series_name}: Yeni kitap yok (${res.total_remote} kitap tarandı).`);
    }
    await refreshAll();
    updateHeader();
  } catch (e) {
    showToast('Kontrol hatası: ' + e.message, true);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = '🔄 Kontrol Et';
    }
  }
}

async function checkAllSeries() {
  try {
    await api('/api/check-all', { method: 'POST' });
    startPollingCheckStatus();
  } catch (e) {
    showToast('Başlatılamadı: ' + e.message, true);
  }
}

function startPollingCheckStatus() {
  const banner = document.getElementById('progress-banner');
  const textEl = document.getElementById('progress-text');
  const countEl = document.getElementById('progress-count');
  banner.classList.remove('hidden');

  clearInterval(state.pollTimer);
  state.pollTimer = setInterval(async () => {
    try {
      const st = await api('/api/check-status');
      if (st.running) {
        textEl.textContent = `Taranıyor: ${st.current_series || '...'}`;
        countEl.textContent = st.total ? `${st.current} / ${st.total}` : '';
      } else {
        clearInterval(state.pollTimer);
        banner.classList.add('hidden');
        const totalNew = st.last_result ? st.last_result.total_new : 0;
        showToast(
          totalNew > 0
            ? `Kontrol tamamlandı: ${totalNew} yeni kitap bulundu ve Excel'e eklendi!`
            : 'Tüm diziler kontrol edildi, yeni kitap yok.'
        );
        await refreshAll();
        updateHeader();
      }
    } catch {}
  }, 1000);
}

async function syncFromExcel() {
  try {
    const res = await api('/api/import-excel', { method: 'POST' });
    showToast(`Excel senkronize edildi: ${res.files} dosya, ${res.books_added} yeni satır aktarıldı.`);
    await refreshAll();
    updateHeader();
  } catch (e) {
    showToast('Excel içe aktarma hatası: ' + e.message, true);
  }
}

// Modals
function openAddSeriesModal() {
  document.getElementById('add-series-form').reset();
  document.getElementById('series-modal').classList.remove('hidden');
}
function closeAddSeriesModal() {
  document.getElementById('series-modal').classList.add('hidden');
}

async function submitNewSeries(e) {
  e.preventDefault();
  const btn = document.getElementById('btn-submit-series');
  btn.disabled = true;
  btn.textContent = 'Ekleniyor...';
  try {
    const payload = {
      name: document.getElementById('new-series-name').value.trim(),
      publisher: document.getElementById('new-series-publisher').value.trim(),
      source_url: document.getElementById('new-series-url').value.trim(),
      sheet_name: document.getElementById('new-series-sheet').value.trim(),
      edition_filter: document.getElementById('new-series-edition').value,
      auto_update: Boolean(document.getElementById('new-series-url').value.trim()),
      fetch_now: document.getElementById('new-series-fetch').checked,
    };
    const res = await api('/api/series', { method: 'POST', body: JSON.stringify(payload) });
    closeAddSeriesModal();
    const added = res.check ? res.check.new_count : 0;
    showToast(`"${payload.name}" eklendi${added ? ` (${added} kitap çekildi)` : ''}.`);
    await refreshAll();
    selectSeries(res.id);
  } catch (err) {
    showToast('Hata: ' + err.message, true);
  } finally {
    btn.disabled = false;
    btn.textContent = 'Kaydet ve Ekle';
  }
}

async function openLogsModal() {
  document.getElementById('logs-modal').classList.remove('hidden');
  const logs = await api('/api/logs');
  const body = document.getElementById('logs-body');
  if (!logs.length) {
    body.innerHTML = '<p class="text-xs text-slate-500 p-4 text-center">Henüz kontrol geçmişi yok.</p>';
    return;
  }
  body.innerHTML = logs.map((l) => `
    <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3">
      <div class="min-w-0">
        <div class="text-xs font-semibold text-slate-800 dark:text-slate-200">${esc(l.series_name)}</div>
        <div class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">${esc(l.message)}</div>
      </div>
      <div class="text-right shrink-0">
        <span class="text-[10px] px-2 py-0.5 rounded-full ${l.status === 'error' ? 'bg-rose-500/20 text-rose-700 dark:text-rose-300' : l.new_count > 0 ? 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300' : 'bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400'}">
          ${l.status === 'error' ? 'Hata' : l.new_count > 0 ? `+${l.new_count} Yeni` : 'Güncel'}
        </span>
        <div class="text-[10px] text-slate-400 dark:text-slate-500 mt-1 font-mono">${esc(l.checked_at.replace('T', ' '))}</div>
      </div>
    </div>
  `).join('');
}
function closeLogsModal() {
  document.getElementById('logs-modal').classList.add('hidden');
}

function openStatsModal() {
  const st = state.lastStats || {};
  const total = st.total_books || 1;
  const ownedPct = Math.round(((st.owned_books || 0) / total) * 100);
  const readPct = Math.round(((st.read_books || 0) / total) * 100);
  const body = document.getElementById('stats-body');
  body.innerHTML = `
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
      <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
        <div class="text-[11px] text-slate-500">Toplam Kitap</div>
        <div class="text-xl font-bold mt-0.5">${st.total_books || 0}</div>
      </div>
      <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
        <div class="text-[11px] text-slate-500">Kitaplığımda</div>
        <div class="text-xl font-bold text-brand-600 dark:text-brand-400 mt-0.5">${st.owned_books || 0} <span class="text-xs font-normal text-slate-400">(%${ownedPct})</span></div>
      </div>
      <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
        <div class="text-[11px] text-slate-500">Okundu</div>
        <div class="text-xl font-bold text-emerald-600 dark:text-emerald-400 mt-0.5">${st.read_books || 0} <span class="text-xs font-normal text-slate-400">(%${readPct})</span></div>
      </div>
      <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
        <div class="text-[11px] text-slate-500">İstek Listesi</div>
        <div class="text-xl font-bold text-violet-600 dark:text-violet-400 mt-0.5">${st.wishlist_books || 0}</div>
      </div>
    </div>
    <div class="space-y-2.5 pt-2">
      <div class="text-xs font-semibold text-slate-600 dark:text-slate-300">Dizi Tamamlama Oranları</div>
      ${state.series.map((s) => {
        const pOwned = s.total_books ? Math.round(((s.owned_count || 0) / s.total_books) * 100) : 0;
        return `
          <div class="space-y-1">
            <div class="flex justify-between text-xs">
              <span class="truncate font-medium">${esc(s.name)}</span>
              <span class="text-slate-500 shrink-0">${s.owned_count || 0} / ${s.total_books} (%${pOwned})</span>
            </div>
            <div class="h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
              <div class="h-full bg-brand-500 rounded-full" style="width:${pOwned}%"></div>
            </div>
          </div>
        `;
      }).join('')}
    </div>
  `;
  document.getElementById('stats-modal').classList.remove('hidden');
}
function closeStatsModal() {
  document.getElementById('stats-modal').classList.add('hidden');
}

function openSettingsModal() {
  document.getElementById('settings-excel-dir').value = state.excelDir || '';
  document.getElementById('settings-modal').classList.remove('hidden');
}
function closeSettingsModal() {
  document.getElementById('settings-modal').classList.add('hidden');
}
async function saveSettings() {
  const dir = document.getElementById('settings-excel-dir').value.trim();
  try {
    const res = await api('/api/settings', { method: 'POST', body: JSON.stringify({ excel_dir: dir }) });
    state.excelDir = res.excel_dir;
    showToast('Ayarlar kaydedildi.');
    closeSettingsModal();
  } catch (e) {
    showToast('Hata: ' + e.message, true);
  }
}
async function openFolder(target) {
  try {
    await api('/api/open-folder', { method: 'POST', body: JSON.stringify({ target }) });
  } catch (e) {
    showToast('Klasör açılamadı: ' + e.message, true);
  }
}

async function exportSeriesToExcel(seriesId) {
  try {
    const res = await api(`/api/series/${seriesId}/export-excel`, { method: 'POST' });
    showToast(`Excel güncellendi (${res.updated_rows} satır işlendi, yedek alındı).`);
  } catch (e) {
    showToast('Excel aktarım hatası: ' + e.message, true);
  }
}

async function runScraperHealthCheck() {
  const btn = document.getElementById('btn-health-check');
  const box = document.getElementById('health-results');
  btn.disabled = true;
  btn.textContent = '⏳ Yayınevi kaynakları test ediliyor...';
  box.classList.remove('hidden');
  box.innerHTML = '<div class="text-xs text-slate-400 p-2">Kontrol ediliyor...</div>';
  try {
    const res = await api('/api/health-scrapers');
    box.innerHTML = res.results.map((r) => `
      <div class="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800 text-xs">
        <div class="min-w-0">
          <div class="font-medium truncate">${esc(r.series_name)}</div>
          <div class="text-[10px] text-slate-400">${esc(r.adapter)} · ${r.elapsed_ms} ms ${r.error ? '· ' + esc(r.error) : ''}</div>
        </div>
        <span class="text-[10px] px-2 py-0.5 rounded-full shrink-0 ${r.ok ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300' : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'}">
          ${r.ok ? `✓ OK (${r.sample_count})` : '✕ Hata'}
        </span>
      </div>
    `).join('');
  } catch (e) {
    box.innerHTML = `<div class="text-xs text-rose-500 p-2">Hata: ${esc(e.message)}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = '🩺 Yayınevi Kaynak Sağlığını Test Et';
  }
}

// Initial boot: restore last window size/maximized state, theme, view, and display mode
applyTheme(state.theme);
setDisplayMode(state.displayMode);
_programmaticResizeUntil = Date.now() + 800;
api('/api/window/restore-state', { method: 'POST' })
  .then((res) => {
    setLayoutMode((res && res.mode) || state.layoutMode, false);
  })
  .catch(() => setLayoutMode(state.layoutMode, false));

refreshAll().then(() => {
  // Validate restored series still exists
  if (state.currentView === 'series' && !state.series.some((s) => s.id === state.selectedSeriesId)) {
    state.currentView = 'all';
    state.selectedSeriesId = null;
  }
  if (state.currentView === 'series' && state.selectedSeriesId) {
    const s = state.series.find((x) => x.id === state.selectedSeriesId);
    const edSel = document.getElementById('filter-edition');
    if (edSel && s) edSel.value = (s.edition_filter || 'paperback') === 'all' ? '' : (s.edition_filter || 'paperback');
  }
  renderSidebar();
  updateHeader();
  loadBooks();
});
