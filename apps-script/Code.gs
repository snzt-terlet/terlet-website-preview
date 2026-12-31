// Terlet website: geeft agenda, documenten en foto's direct uit Google door aan de website.
// Plak dit in een nieuw Apps Script-project (script.google.com) en publiceer het als web-app:
// Uitvoeren als: ikzelf, Toegang: iedereen. Zet de web-app-URL in index.html bij API_URL.
const CAL_ID = 'c_ae71c9efbd6dab3baf38117d4f769cfcfdd23f69a28116cd6d508b415aea71a7@group.calendar.google.com';
const DOCS_FOLDER = '1wB3RXqnUNY2Pz-HDodSp3Eb8Yb4ki13Z';   // map Openbaar
const FOTOS_FOLDER = '1UaZfaQgEddpM0yPhkukKNjDwTPaZU37_';  // map Fotos
const TZ = 'Europe/Amsterdam';

function doGet() {
  return ContentService.createTextOutput(data_()).setMimeType(ContentService.MimeType.JSON);
}

function data_() {
  const cache = CacheService.getScriptCache();
  let out = cache.get('data');
  if (!out) {
    out = JSON.stringify(build_());
    cache.put('data', out, 60); // hooguit 1 minuut oud
  }
  return out;
}

// ---- Bezoekersstatistieken ----
// Telt per dag in de Google Sheet 'Websitestatistieken Terlet' (alleen zichtbaar voor de eigenaar).
// Er worden alleen aantallen bewaard: geen IP-adressen, cookies of andere persoonsgegevens.
// Eenmalig: voer hierboven de functie 'statistiekenInstellen' uit en geef toestemming, daarna opnieuw implementeren.
const PAGINAS = ['home', 'over', 'piloten', 'weer', 'veld', 'stalling', 'clubs', 'nieuws', 'agenda', 'documenten', 'ddwv', 'contact', 'fotos'];
const APPARATEN = ['telefoon', 'tablet', 'computer'];
const TELKOP = ['Datum', 'Soort', 'Naam', 'Aantal'];

function statistiekenInstellen() {
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty('STATS_SHEET')) {
    const ss = SpreadsheetApp.create('Websitestatistieken Terlet');
    const sh = ss.getSheets()[0].setName('Tellingen');
    sh.getRange('A:C').setNumberFormat('@');
    sh.getRange(1, 1, 1, 4).setValues([TELKOP]).setFontWeight('bold');
    sh.setFrozenRows(1);
    props.setProperty('STATS_SHEET', ss.getId());
  }
  Logger.log('Klaar: ' + SpreadsheetApp.openById(props.getProperty('STATS_SHEET')).getUrl());
}

function doPost(e) {
  const id = PropertiesService.getScriptProperties().getProperty('STATS_SHEET');
  let o = null;
  try { o = JSON.parse(e.postData.contents); } catch (err) {}
  const tellingen = id && o ? tellingen_(o) : [];
  if (tellingen.length) {
    const lock = LockService.getScriptLock();
    if (lock.tryLock(15000)) {
      try { telOp_(SpreadsheetApp.openById(id).getSheetByName('Tellingen'), tellingen); }
      finally { lock.releaseLock(); }
    }
  }
  return ContentService.createTextOutput('ok');
}

// Alleen bekende waarden tellen mee, zodat niemand willekeurige tekst in de sheet kan zetten.
function tellingen_(o) {
  const t = [];
  if (PAGINAS.indexOf(o.pagina) >= 0) {
    t.push(['pagina', o.pagina]);
    if (o.bezoek === 1) {
      t.push(['bezoek', 'totaal']);
      if (APPARATEN.indexOf(o.apparaat) >= 0) t.push(['apparaat', o.apparaat]);
      const h = String(o.herkomst || '').toLowerCase();
      t.push(['herkomst', !h ? 'rechtstreeks' : /^[a-z0-9][a-z0-9.-]{2,59}$/.test(h) ? h.replace(/^www\./, '') : 'overig']);
    }
  } else if (o.document) {
    const doc = JSON.parse(data_()).documenten.items.filter(d => d.id === o.document)[0];
    if (doc) t.push(['document', doc.naam]);
  }
  return t;
}

// Nieuwste dag staat bovenaan; alleen de bovenste rijen hoeven te worden doorzocht.
function telOp_(sh, tellingen) {
  const dag = Utilities.formatDate(new Date(), TZ, 'yyyy-MM-dd');
  const n = Math.min(sh.getLastRow() - 1, 300);
  const rijen = n > 0 ? sh.getRange(2, 1, n, 4).getValues() : [];
  const vandaag = rijen.filter(r => r[0] === dag);
  tellingen.forEach(t => {
    if (t[0] === 'herkomst' && !vandaag.some(r => r[1] === 'herkomst' && r[2] === t[1]) &&
        vandaag.filter(r => r[1] === 'herkomst').length >= 40) t[1] = 'overig';
    const i = rijen.findIndex(r => r[0] === dag && r[1] === t[0] && r[2] === t[1]);
    if (i >= 0) {
      rijen[i][3] = Number(rijen[i][3]) + 1;
      sh.getRange(i + 2, 4).setValue(rijen[i][3]);
    } else {
      const rij = [dag, t[0], t[1], 1];
      sh.insertRowBefore(2);
      sh.getRange(2, 1, 1, 3).setNumberFormat('@');
      sh.getRange(2, 1, 1, 4).setFontWeight('normal').setValues([rij]);
      rijen.unshift(rij);
      vandaag.push(rij);
    }
  });
}

function plain_(s) {
  return String(s || '')
    .replace(/<br\s*\/?>|<\/p>|<\/div>|<\/li>/gi, '\n')
    .replace(/<[^>]+>/g, '')
    .replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"').replace(/&#39;/g, "'")
    .replace(/\n{3,}/g, '\n\n').trim();
}

function agenda_() {
  const now = new Date();
  const from = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const until = new Date(from.getTime() + 400 * 864e5);
  const d = x => Utilities.formatDate(x, TZ, 'yyyy-MM-dd');
  return CalendarApp.getCalendarById(CAL_ID).getEvents(from, until).slice(0, 50).map(e => {
    const allday = e.isAllDayEvent();
    const s = e.getStartTime();
    const last = allday ? new Date(e.getEndTime().getTime() - 864e5) : e.getEndTime();
    return {
      start: allday ? d(s) : Utilities.formatDate(s, TZ, "yyyy-MM-dd'T'HH:mm:ssXXX"),
      eind: d(last) !== d(s) ? d(last) : '',
      heledag: allday,
      titel: e.getTitle(),
      tekst: plain_(e.getDescription()),
      locatie: e.getLocation() || ''
    };
  });
}

function documenten_(folder, prefix, depth) {
  let items = [];
  const files = folder.getFiles();
  while (files.hasNext()) {
    const f = files.next();
    items.push({ id: f.getId(), naam: f.getName(), map: prefix,
                 gewijzigd: Utilities.formatDate(f.getLastUpdated(), TZ, 'd-M-yyyy') });
  }
  if (depth < 2) {
    const subs = folder.getFolders();
    while (subs.hasNext()) {
      const s = subs.next();
      items = items.concat(documenten_(s, prefix ? prefix + ' / ' + s.getName() : s.getName(), depth + 1));
    }
  }
  return items;
}

function fotos_() {
  const items = [];
  const files = DriveApp.getFolderById(FOTOS_FOLDER).getFiles();
  while (files.hasNext()) {
    const f = files.next();
    if (String(f.getMimeType()).indexOf('image/') === 0) {
      items.push({ naam: f.getName(), src: 'https://lh3.googleusercontent.com/d/' + f.getId() + '=w1920' });
    }
  }
  return items.sort((a, b) => a.naam.toLowerCase() < b.naam.toLowerCase() ? -1 : 1);
}

function build_() {
  const docs = documenten_(DriveApp.getFolderById(DOCS_FOLDER), '', 0)
    .sort((a, b) => (a.map + '\u0000' + a.naam.toLowerCase()) < (b.map + '\u0000' + b.naam.toLowerCase()) ? -1 : 1);
  let weer = null;
  try { weer = weer_(); } catch (e) {}
  return { agenda: { items: agenda_() }, documenten: { items: docs }, fotos: { items: fotos_() }, weer: weer };
}

// ---- Zweefvliegweer ----
// KNMI-weerbulletin kleine luchtvaart, METAR en TAF van alle KNMI-velden; de website kiest zelf welke hij toont.
const KNMI = 'https://www.knmi.nl/nederland-nu/luchtvaart/';

function pre_(url) {
  try {
    const r = UrlFetchApp.fetch(url, { muteHttpExceptions: true });
    if (r.getResponseCode() !== 200) return '';
    const m = r.getContentText().match(/<pre[^>]*>([\s\S]*?)<\/pre>/);
    return m ? plain_(m[1]) : '';
  } catch (e) { return ''; }
}

// Alle berichten van één soort, per veld (EHxx), zodat de website zelf kiest welke hij toont.
function alle_(tekst, soort) {
  const r = {};
  const re = new RegExp('\\b(' + soort + ' (?:COR |AMD )?(EH[A-Z]{2})\\b[\\s\\S]*?)=', 'g');
  let m;
  while ((m = re.exec(tekst))) if (!r[m[2]]) r[m[2]] = m[1].replace(/\s+/g, ' ').trim();
  return r;
}

function awc_(soort, icao) {
  try {
    const r = UrlFetchApp.fetch('https://aviationweather.gov/api/data/' + soort.toLowerCase() + '?ids=' + icao + '&format=raw', { muteHttpExceptions: true });
    const t = r.getResponseCode() === 200 ? r.getContentText().trim().split('\n\n')[0] : '';
    return t ? t.replace(/\s+/g, ' ').replace(/=$/, '').trim() : null;
  } catch (e) { return null; }
}

function weer_() {
  const b = pre_(KNMI + 'weerbulletin-kleine-luchtvaart');
  const m = b.match(/ZCZC\s*([\s\S]*?)\s*NNNN/);
  const w = pre_(KNMI + 'vliegveldwaarnemingen');
  const v = pre_(KNMI + 'vliegveldverwachtingen');
  const metar = alle_(w, 'METAR'), taf = alle_(v, 'TAF');
  ['EHDL', 'EHLW', 'EHEH'].forEach(i => { if (!metar[i]) metar[i] = awc_('METAR', i); });
  ['EHLE', 'EHEH', 'EHLW'].forEach(i => { if (!taf[i]) taf[i] = awc_('TAF', i); });
  return {
    opgehaald: new Date().toISOString(),
    bulletin: (m ? m[1] : b).trim() || null,
    metar: metar,
    taf: taf
  };
}
