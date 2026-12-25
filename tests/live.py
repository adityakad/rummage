"""Use a running copy of Rummage the way a visitor would, then check how much memory it needed.

    python tests/live.py http://localhost:8000 [process id]

The free server stops anything that goes over 512 MB. Memory is only measured on Linux.
"""
import io
import json
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw

MOST = 470  # MB, which leaves a little room under 512


def peak():
    """The most memory the server has used so far, in MB."""
    if len(sys.argv) < 3 or sys.platform != "linux":
        return None
    return int(next(line for line in open(f"/proc/{sys.argv[2]}/status") if line.startswith("VmHWM")).split()[1]) // 1024


def done(what):
    print(f"{what} [{peak() or '?'} MB]", flush=True)


def complain(kind, error, trace):
    """GitHub only shows logs to people who are signed in, but anyone can read a line like this one."""
    line = traceback.extract_tb(trace)[-1] if trace else None
    print(f"::error::{kind.__name__}: {error}{f' (line {line.lineno}: {line.line})' if line else ''} [{peak() or '?'} MB]", flush=True)
    sys.__excepthook__(kind, error, trace)


def ask(path, body=None):
    with urllib.request.urlopen(urllib.request.Request(site + path, body), timeout=60) as r:
        return r.read()


def search(q, way="search"):
    return json.loads(ask(f"/api/{way}?q={urllib.parse.quote(q)}"))


def jpeg(im, quality=75):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=quality)
    return b.getvalue()


def doodle():
    """A mug: a cup and a handle."""
    im = Image.new("RGB", (400, 400), "white")
    d = ImageDraw.Draw(im)
    d.line([(110, 110), (120, 300), (250, 300), (260, 110), (110, 110)], "black", 8)
    d.arc((225, 150, 330, 260), -90, 90, "black", 8)
    return im


sys.excepthook = complain
site = sys.argv[1].rstrip("/")
for _ in range(60):
    try:
        done(ask("/healthz").decode())
        break
    except (urllib.error.URLError, ConnectionError):
        time.sleep(1)
else:
    raise RuntimeError("It never started.")

assert b"Rummage" in ask("/")

r = search("surge protecter")
done(f"typo: {r['fixed']} -> {r['cards'][0]['name']}")
assert "surge protector" in " ".join(c["name"].lower() for c in r["cards"][:5])

first = search("desk lamp")["cards"][0]
photo = Image.open(io.BytesIO(ask(f"/photo/{first['i']}.webp"))).convert("RGBA")
sheet = Image.new("RGB", photo.size, "white")
sheet.paste(photo, (0, 0), photo)
found = json.loads(ask("/api/photo", jpeg(sheet)))["cards"]
done(f"photo: {first['name']} -> {found[0]['name']}")
assert first["i"] in [c["i"] for c in found[:10]]

done(f"drawing: {json.loads(ask('/api/photo?drawing=true', jpeg(doodle())))['guess']}")
assert json.loads(ask(f"/api/like/{first['i']}?but=red"))["cards"]
done("like this, but red")
assert search("desk lamp", "old")["cards"]
done("the old search")

# a crowd: big photos, drawings and searches, all at once
big = jpeg(Image.effect_noise((1400, 1400), 40).convert("RGB"), 25)
jobs = [(f"/api/photo?drawing={'true' if i % 2 else 'false'}", big) for i in range(16)]
jobs += [(f"/api/search?q={urllib.parse.quote(q)}", None) for q in ["red mug", "sofa", "phone case", "running shoes", "rug", "earrings", "chair", "shelf"] * 5]
with ThreadPoolExecutor(16) as crowd:
    assert all(crowd.map(lambda job: json.loads(ask(*job))["cards"], jobs))
done(f"{len(jobs)} searches at once, 16 of them with a {len(big) // 1000} KB photo")

if peak():
    assert peak() < MOST, f"{peak()} MB is too close to the free server's 512 MB. It has to stay under {MOST}."
print("all good")
