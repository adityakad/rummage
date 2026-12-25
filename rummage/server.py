"""The website and its API."""
from __future__ import annotations

import io
import os
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image

from .old import Old
from .shop import Shop

ROOT = Path(__file__).parent.parent
DATA = Path(os.environ.get("RUMMAGE_DATA", ROOT / "data"))
PER_MINUTE = {"search": 90, "photo": 20, "old": 30}
MOST = 600_000                      # bytes. The page shrinks photos to about 40,000 before sending them.
Image.MAX_IMAGE_PIXELS = 2_000_000

hits: dict[tuple[str, str], deque] = defaultdict(deque)
counting, making_old = threading.Lock(), threading.Lock()
at_once = threading.Semaphore(2)
looking = threading.Lock()          # one photo at a time. Opened up, a big one takes 100 times the memory of its file.
shop: Shop
spots: np.ndarray
old: Old | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global shop, spots
    shop, spots = Shop(DATA), np.load(DATA / "photos.npy")
    shop.search("chair")                # loads the word models, so the first visitor doesn't wait
    yield


app = FastAPI(title="Rummage", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=800)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if not path.startswith("/api/docs"):
        response.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
                                                       "img-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def limit(request: Request, what: str) -> None:
    key, now = (request.client.host if request.client else "?", what), time.time()
    with counting:
        recent = hits[key]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= PER_MINUTE[what]:
            raise HTTPException(429, "That's a lot of rummaging at once. Give it a minute.")
        recent.append(now)
        if len(hits) > 5000:
            for k in [k for k, v in hits.items() if not v or now - v[-1] > 60]:
                del hits[k]


def card(i: int) -> dict:
    p = shop.products[i]
    return {"i": int(i), "name": p["n"], "kind": shop.kinds[p["k"]], "color": p["c"], "s": p["s"], "x": p["x"], "versions": shop.versions[shop.twin[i]] - 1}


def answer(r: dict, start: float) -> dict:
    """The best matches, and the marks each judge gave them."""
    cards = [dict(card(i), why={k: round(float(max(m[i], 0)), 2) for k, m in r["marks"].items()}) for i in r["order"]]
    return {"cards": cards, "of": len(shop.products), "fixed": r["fixed"], "changed": r["changed"], "guess": r.get("guess"), "ms": round((time.perf_counter() - start) * 1000)}


@app.get("/api/search")
def search(request: Request, q: str = Query(max_length=120), n: int = Query(24, ge=1, le=48), fix: bool = True):
    limit(request, "search")
    if not q.strip():
        raise HTTPException(422, "Type something first.")
    with at_once:
        start = time.perf_counter()
        return answer(shop.search(q.strip(), n, fix), start)


@app.get("/api/like/{i}")
def like(request: Request, i: int, but: str = Query("", max_length=80), n: int = Query(24, ge=1, le=48)):
    limit(request, "search")
    if not 0 <= i < len(shop.products):
        raise HTTPException(404, "There's nothing there.")
    with at_once:
        start = time.perf_counter()
        return dict(answer(shop.like(i, but.strip(), n), start), first=dict(card(i), about=shop.products[i]["t"]))


def see(data: bytes, but: str, n: int, drawing: bool) -> dict:
    with looking:
        try:
            with Image.open(io.BytesIO(data)) as im:
                if im.format not in ("JPEG", "PNG", "WEBP") or im.width * im.height > Image.MAX_IMAGE_PIXELS:
                    raise ValueError
                im.load()
                picture = im.convert("RGB")
        except Exception:
            raise HTTPException(415, "That file isn't a photo I can open. Try a JPG or a PNG.") from None
        with at_once:
            start = time.perf_counter()
            return answer(shop.drawing(picture, n) if drawing else shop.see(picture, but, n), start)


@app.post("/api/photo")
async def photo(request: Request, but: str = Query("", max_length=80), n: int = Query(24, ge=1, le=48), drawing: bool = False):
    """The picture is looked at once and forgotten. It's never saved."""
    limit(request, "photo")
    data = b""
    async for piece in request.stream():
        data += piece
        if len(data) > MOST:
            raise HTTPException(413, "That photo is too big.")
    return await run_in_threadpool(see, data, but.strip(), n, drawing)


@app.get("/api/old")
def old_way(request: Request, q: str = Query(max_length=120), n: int = Query(8, ge=1, le=48)):
    """The same search done with the old recipe, to compare."""
    global old
    limit(request, "old")
    with making_old:
        if old is None:
            old = Old([p["n"] for p in shop.products])
    with at_once:
        start = time.perf_counter()
        s = old(q, shop.meaning @ shop.read([q])[0])
        return {"cards": [card(i) for i in shop.best(s, n)], "ms": round((time.perf_counter() - start) * 1000)}


@app.get("/photo/{i}.webp")
def picture(i: int):
    """One cut-out product photo, read straight out of the big files they're packed in."""
    if not 0 <= i < len(spots):
        raise HTTPException(404, "There's nothing there.")
    pack, at, size = (int(v) for v in spots[i])
    with open(DATA / f"photos-{pack}.bin", "rb") as f:
        f.seek(at)
        return Response(f.read(size), media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/healthz")
def health():
    return {"ok": True, "products": len(shop.products)}


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "web" / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/", StaticFiles(directory=ROOT / "web"))
