// Modal dialogs, backup sync, batch enrichment & health check handlers for Libretto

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
    const extra = res.synced_to ? ' ve bulut klasörüne kopyalandı' : '';
    showToast(`Yedek oluşturuldu: ${res.filename}${extra}`);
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
    <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
      <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
        <div class="text-[11px] text-slate-500">Kapak Eksik</div>
        <div class="text-sm font-semibold mt-0.5">${st.missing_cover_books || 0} kitap</div>
      </div>
      <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
        <div class="text-[11px] text-slate-500">Yazar Eksik</div>
        <div class="text-sm font-semibold mt-0.5">${st.missing_author_books || 0} kitap</div>
      </div>
      <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
        <div class="text-[11px] text-slate-500">Son Kaynak Sağlığı</div>
        <div class="text-sm font-semibold mt-0.5">${state.lastHealth ? `${state.lastHealth.healthy}/${state.lastHealth.checked} sağlıklı` : 'Henüz taranmadı'}</div>
      </div>
    </div>
    <div class="flex items-center justify-between gap-3 p-3 rounded-xl bg-brand-600/10 border border-brand-500/20">
      <div class="text-xs text-slate-700 dark:text-slate-300" id="enrich-status-text">
        Eksik kapak ve yazar bilgilerini arka planda topluca tamamla (her seferde 25 kitap).
      </div>
      <button onclick="startBatchEnrich()" id="btn-enrich-missing" class="px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-500 text-white text-xs font-medium shrink-0 transition">
        ✨ Eksikleri Tamamla
      </button>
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

async function startBatchEnrich() {
  const btn = document.getElementById('btn-enrich-missing');
  const txt = document.getElementById('enrich-status-text');
  if (btn) btn.disabled = true;
  try {
    const res = await api('/api/enrich-missing?limit=25', { method: 'POST' });
    if (!res.started) {
      if (txt) txt.textContent = res.message || 'Başlatılamadı.';
      if (btn) btn.disabled = false;
      return;
    }
    const timer = setInterval(async () => {
      try {
        const st = await api('/api/enrich-status');
        if (st.running) {
          if (txt) txt.textContent = `Tamamlanıyor (${st.current}/${st.total}) · ${st.enriched} güncellendi — ${st.current_book}`;
        } else {
          clearInterval(timer);
          if (txt) txt.textContent = `Bitti: ${st.total} kitap tarandı, ${st.enriched} kayıt güncellendi.`;
          if (btn) btn.disabled = false;
          await refreshAll();
        }
      } catch {
        clearInterval(timer);
        if (btn) btn.disabled = false;
      }
    }, 1000);
  } catch (e) {
    showToast('Toplu tamamlama hatası: ' + e.message, true);
    if (btn) btn.disabled = false;
  }
}

function openSettingsModal() {
  document.getElementById('settings-excel-dir').value = state.excelDir || '';
  const syncEl = document.getElementById('settings-sync-dir');
  if (syncEl) syncEl.value = state.syncBackupDir || '';
  document.getElementById('settings-modal').classList.remove('hidden');
}
function closeSettingsModal() {
  document.getElementById('settings-modal').classList.add('hidden');
}
async function saveSettings() {
  const dir = document.getElementById('settings-excel-dir').value.trim();
  const syncEl = document.getElementById('settings-sync-dir');
  const syncDir = syncEl ? syncEl.value.trim() : null;
  try {
    const payload = { excel_dir: dir };
    if (syncDir !== null) payload.sync_backup_dir = syncDir;
    const res = await api('/api/settings', { method: 'POST', body: JSON.stringify(payload) });
    state.excelDir = res.excel_dir;
    state.syncBackupDir = res.sync_backup_dir || '';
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
    state.lastHealth = { checked: res.checked, healthy: res.healthy, failed: res.failed, checked_at: res.checked_at };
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
