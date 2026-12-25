"""Use a running copy of Rummage the way a visitor would, then check how much memory it needed.

    python tests/live.py http://localhost:8000 [process id]

The free server stops anything that goes over 512 MB. Memory is only measured on Linux.
"""
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw

MOST = 470  # MB, which leaves a little room under 512


def ask(path, body=None):
    with urllib.request.urlopen(urllib.request.Request(site + path, body), timeout=60) as r:
        return r.read()


def search(q, way="search"):
    return json.loads(ask(f"/api/{way}?q={urllib.parse.quote(q)}"))


def jpeg(im):
    b = io.BytesIO()
    im.save(b, "JPEG")
    return b.getvalue()


def doodle():
    """A mug: a cup and a handle."""
    im = Image.new("RGB", (400, 400), "white")
    d = ImageDraw.Draw(im)
    d.line([(110, 110), (120, 300), (250, 300), (260, 110), (110, 110)], "black", 8)
    d.arc((225, 150, 330, 260), -90, 90, "black", 8)
    return im


site = sys.argv[1].rstrip("/")
for _ in range(60):
    try:
        print(ask("/healthz").decode())
        break
    except (urllib.error.URLError, ConnectionError):
        time.sleep(1)
else:
    raise SystemExit("It never started.")

assert b"Rummage" in ask("/")

r = search("surge protecter")
print("typo:", r["fixed"], "->", r["cards"][0]["name"])
assert "surge protector" in " ".join(c["name"].lower() for c in r["cards"][:5])

first = search("desk lamp")["cards"][0]
photo = Image.open(io.BytesIO(ask(f"/photo/{first['i']}.webp"))).convert("RGBA")
sheet = Image.new("RGB", photo.size, "white")
sheet.paste(photo, (0, 0), photo)
found = json.loads(ask("/api/photo", jpeg(sheet)))["cards"]
print("photo:", first["name"], "->", found[0]["name"])
assert first["i"] in [c["i"] for c in found[:10]]

print("drawing:", json.loads(ask("/api/photo?drawing=true", jpeg(doodle())))["guess"])
assert json.loads(ask(f"/api/like/{first['i']}?but=red"))["cards"]
assert search("desk lamp", "old")["cards"]

# several people at once
with ThreadPoolExecutor(8) as crowd:
    assert all(crowd.map(lambda q: search(q)["cards"], ["red mug", "sofa", "phone case", "running shoes", "rug", "earrings", "chair", "shelf"] * 5))

if len(sys.argv) > 2 and sys.platform == "linux":
    most = int(next(line for line in open(f"/proc/{sys.argv[2]}/status") if line.startswith("VmHWM")).split()[1]) // 1024
    print(f"memory: {most} MB at the most")
    assert most < MOST, f"That's too close to the free server's 512 MB. It has to stay under {MOST}."
print("all good")
