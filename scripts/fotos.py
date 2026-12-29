"""Haalt de foto's uit de openbare Drive-map 'fotos', verkleint ze voor snelle weergave op telefoons
en schrijft fotos/ plus fotos.json. Vul hieronder het ID van de map in (uit de link: /folders/<ID>)."""
import io, json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from documenten import entries, get

FOLDER = "1UaZfaQgEddpM0yPhkukKNjDwTPaZU37_"
EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif", ".tif", ".tiff")

def main(out="fotos.json", folder_dir="fotos"):
    os.makedirs(folder_dir, exist_ok=True)
    items = []
    if FOLDER:
        from PIL import Image, ImageOps
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
        except ImportError:
            pass
        files = [e for e in entries(get(f"https://drive.google.com/embeddedfolderview?id={FOLDER}"))
                 if not e["map"]]  # ook bestanden zonder extensie; geen afbeelding = overslaan
        files.sort(key=lambda e: e["naam"].lower())
        for e in files:
            dest = os.path.join(folder_dir, e["id"] + ".jpg")
            if True:  # altijd opnieuw ophalen, zodat een vervangen foto ook wordt bijgewerkt
                try:
                    req = urllib.request.Request(
                        f"https://drive.usercontent.google.com/download?id={e['id']}&export=download",
                        headers={"User-Agent": "Mozilla/5.0 (terlet-website)"})
                    data = urllib.request.urlopen(req, timeout=120).read()
                    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
                    im.thumbnail((1920, 1280))
                    im.save(dest, "JPEG", quality=80, optimize=True, progressive=True)
                except Exception as ex:
                    print("overgeslagen:", e["naam"], ex)
                    continue
            items.append({"src": f"{folder_dir}/{e['id']}.jpg", "naam": e["naam"]})
    keep = {os.path.basename(i["src"]) for i in items}
    for f in os.listdir(folder_dir):
        if f not in keep and f != ".gitkeep":
            os.remove(os.path.join(folder_dir, f))
    json.dump({"items": items}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(items)} foto's")

if __name__ == "__main__":
    main(*sys.argv[1:])
