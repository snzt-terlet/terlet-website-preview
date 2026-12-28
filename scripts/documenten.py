"""Leest de openbare Drive-map 'Openbaar' en schrijft de bestandenlijst naar documenten.json.
Gebruikt de openbare mapweergave van Google Drive, dus er is geen API-sleutel nodig."""
import html, json, re, sys, urllib.request

FOLDER = "1wB3RXqnUNY2Pz-HDodSp3Eb8Yb4ki13Z"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (terlet-website)", "Accept-Language": "nl"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")

def entries(page):
    out = []
    parts = re.split(r'<div class="flip-entry" id="entry-', page)[1:]
    for part in parts:
        fid = re.match(r'([\w-]+)"', part)
        if not fid:
            continue
        title = re.search(r'class="flip-entry-title">(.*?)</div>', part, re.S)
        href = re.search(r'<a href="([^"]+)"', part)
        date = re.search(r'class="flip-entry-last-modified"><div>(.*?)</div>', part, re.S)
        link = html.unescape(href.group(1)) if href else ""
        out.append({
            "id": fid.group(1),
            "naam": html.unescape(re.sub(r"<[^>]+>", "", title.group(1))).strip() if title else fid.group(1),
            "map": "/folders/" in link,
            "gewijzigd": html.unescape(date.group(1)).strip() if date else "",
        })
    return out

def walk(folder, prefix="", depth=0):
    items = []
    for e in entries(get(f"https://drive.google.com/embeddedfolderview?id={folder}")):
        if e["map"]:
            if depth < 2:
                items += walk(e["id"], prefix + e["naam"] + " / ", depth + 1)
        else:
            items.append({"id": e["id"], "naam": e["naam"], "map": prefix.rstrip(" /"), "gewijzigd": e["gewijzigd"]})
    return items

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "documenten.json"
    if len(sys.argv) > 2:  # test met een opgeslagen pagina
        items = [dict(i, map="") for i in entries(open(sys.argv[2], encoding="utf-8").read()) if not i["map"]]
    else:
        items = walk(FOLDER)
    items.sort(key=lambda i: (i["map"], i["naam"].lower()))
    json.dump({"items": items}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(items)} documenten")
