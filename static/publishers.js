// Publisher brand registry & cached logo rendering helpers (shared across Libretto UI)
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
