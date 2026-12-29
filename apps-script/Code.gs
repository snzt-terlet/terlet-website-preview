// Terlet website: geeft agenda, documenten en foto's direct uit Google door aan de website.
// Plak dit in een nieuw Apps Script-project (script.google.com) en publiceer het als web-app:
// Uitvoeren als: ikzelf, Toegang: iedereen. Zet de web-app-URL in index.html bij API_URL.
const CAL_ID = 'c_ae71c9efbd6dab3baf38117d4f769cfcfdd23f69a28116cd6d508b415aea71a7@group.calendar.google.com';
const DOCS_FOLDER = '1wB3RXqnUNY2Pz-HDodSp3Eb8Yb4ki13Z';   // map Openbaar
const FOTOS_FOLDER = '1UaZfaQgEddpM0yPhkukKNjDwTPaZU37_';  // map Fotos
const TZ = 'Europe/Amsterdam';

function doGet() {
  const cache = CacheService.getScriptCache();
  let out = cache.get('data');
  if (!out) {
    out = JSON.stringify(build_());
    cache.put('data', out, 60); // hooguit 1 minuut oud
  }
  return ContentService.createTextOutput(out).setMimeType(ContentService.MimeType.JSON);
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
  return { agenda: { items: agenda_() }, documenten: { items: docs }, fotos: { items: fotos_() } };
}
