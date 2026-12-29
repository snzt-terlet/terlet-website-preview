"""Leest de openbare Drive-map 'Openbaar' en schrijft de bestandenlijst naar documenten.json.
Gebruikt de openbare mapweergave van Google Drive, dus er is geen API-sleutel nodig."""
import html, json, os, re, sys, urllib.request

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

TYPES = {"application/pdf": "pdf", "image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}
MAX = 40 * 1024 * 1024

def fetch_file(fid):
    """Haalt een openbaar Drive-bestand op; Google Docs/Sheets/Slides worden als pdf geexporteerd."""
    urls = [f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"] + [
        f"https://docs.google.com/{k}/d/{fid}/export?format=pdf" for k in ("document", "spreadsheets", "presentation")]
    for u in urls:
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (terlet-website)"}), timeout=120)
            ctype = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
            data = r.read(MAX + 1)
        except Exception:
            continue
        if len(data) > MAX or ctype.startswith("text/html"):
            continue
        if data[:4] == b"%PDF":
            ctype = "application/pdf"
        return data, ctype
    return None, None

def download(items, folder="docs"):
    os.makedirs(folder, exist_ok=True)
    keep = set()
    for i in items:
        data, ctype = fetch_file(i["id"])
        ext = TYPES.get(ctype)
        if not data or not ext:
            i["src"], i["type"] = "", ""
            print("niet opgehaald:", i["naam"], ctype)
            continue
        name = f"{i['id']}.{ext}"
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)
        keep.add(name)
        i["src"], i["type"] = f"{folder}/{name}", ("pdf" if ext == "pdf" else "img")
    for f in os.listdir(folder):
        if f not in keep and f != ".gitkeep":
            os.remove(os.path.join(folder, f))

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "documenten.json"
    if len(sys.argv) > 2:  # test met een opgeslagen pagina
        items = [dict(i, map="") for i in entries(open(sys.argv[2], encoding="utf-8").read()) if not i["map"]]
    else:
        items = walk(FOLDER)
        download(items)
    items.sort(key=lambda i: (i["map"], i["naam"].lower()))
    json.dump({"items": items}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(items)} documenten")
