"""Haalt de openbare Google Agenda op en schrijft de komende activiteiten naar agenda.json."""
import html, json, re, sys, urllib.request
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo

ICS = ("https://calendar.google.com/calendar/ical/"
       "c_ae71c9efbd6dab3baf38117d4f769cfcfdd23f69a28116cd6d508b415aea71a7%40group.calendar.google.com"
       "/public/basic.ics")
AMS = ZoneInfo("Europe/Amsterdam")

def unfold(text):
    return re.sub(r"\r?\n[ \t]", "", text).splitlines()

def plain(v):
    # Google zet opgemaakte beschrijvingen als HTML in de agenda: maak er platte tekst van.
    v = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", v)
    v = re.sub(r"<[^>]+>", "", v)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(v)).strip()

def unescape(v):
    return plain(v.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",")
             .replace("\\;", ";").replace("\\\\", "\\"))

def parse_dt(name, value):
    params = dict(p.split("=", 1) for p in name.split(";")[1:] if "=" in p)
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        return datetime.strptime(value[:8], "%Y%m%d").date()
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).astimezone(AMS)
    tz = ZoneInfo(params["TZID"]) if "TZID" in params else AMS
    return datetime.strptime(value, "%Y%m%dT%H%M%S").replace(tzinfo=tz).astimezone(AMS)

def events(text):
    ev, out = None, []
    for line in unfold(text):
        if line == "BEGIN:VEVENT":
            ev = {}
        elif line == "END:VEVENT":
            if ev is not None:
                out.append(ev)
            ev = None
        elif ev is not None and ":" in line:
            name, value = line.split(":", 1)
            key = name.split(";")[0].upper()
            if key in ("DTSTART", "DTEND"):
                try:
                    ev[key] = parse_dt(name, value)
                except Exception:
                    pass
            elif key in ("SUMMARY", "DESCRIPTION", "LOCATION", "STATUS"):
                ev[key] = unescape(value)
    return out

def main(path="agenda.json", source=None):
    text = open(source, encoding="utf-8").read() if source else \
        urllib.request.urlopen(urllib.request.Request(ICS, headers={"User-Agent": "terlet-website"}), timeout=30).read().decode("utf-8")
    today = datetime.now(AMS).date()
    items = []
    for e in events(text):
        s = e.get("DTSTART")
        if s is None or e.get("STATUS") == "CANCELLED":
            continue
        allday = isinstance(s, date) and not isinstance(s, datetime)
        end = e.get("DTEND")
        if allday:
            last = (end - timedelta(days=1)) if isinstance(end, date) and not isinstance(end, datetime) and end > s else s
        else:
            last = (end or s).date()
        if last < today:
            continue
        items.append({
            "start": s.isoformat(),
            "eind": last.isoformat() if last != (s if allday else s.date()) else "",
            "heledag": allday,
            "titel": e.get("SUMMARY", ""),
            "tekst": e.get("DESCRIPTION", ""),
            "locatie": e.get("LOCATION", ""),
        })
    items.sort(key=lambda i: i["start"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"items": items[:50]}, f, ensure_ascii=False, indent=1)
    print(f"{len(items)} komende activiteiten")

if __name__ == "__main__":
    main(*sys.argv[1:])
