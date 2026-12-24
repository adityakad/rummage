"""The photo exam: does a photo of a product find that product again?

    phone    the shop's own photo, made to look like a phone picture: tilted, off-centre, dim, soft, on a coloured table
    other    a different studio photo of the same product, if both photos show the whole thing on white

Half the photos were used for tuning. This reports the other half.
"""
import json, os, random, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); RAW = os.environ.get('RUMMAGE_RAW', 'raw')
os.environ.setdefault('RUMMAGE_MODELS', f'{RAW}/models'); sys.path[:0] = [HERE, f'{HERE}/build']


def phone(im, rng):
    im = im.convert('RGB').rotate(rng.uniform(-14, 14), expand=True, fillcolor='white', resample=Image.BICUBIC)
    table = np.array([rng.randint(120, 205) for _ in range(3)], float); a = np.asarray(im, float) / 255; light = np.linspace(.8, 1.1, a.shape[1])[None, :, None]
    im = Image.fromarray(np.clip(a * table * light * 1.05, 0, 255).astype(np.uint8)); w, h = im.size
    return im.crop((int(w * rng.uniform(0, .1)), int(h * rng.uniform(0, .1)), int(w * rng.uniform(.9, 1)), int(h * rng.uniform(.9, 1)))).filter(ImageFilter.GaussianBlur(rng.uniform(.3, 1)))


def start():
    global shop, cut
    from cutout import cut
    from rummage.shop import Shop
    shop = Shop(f'{HERE}/data')


def sit(job):
    i, own, other = job; a, b = Image.open(f'{RAW}/photos/{own}'), Image.open(f'{RAW}/photos/{other}'); place = lambda im: int(((s := shop.see(im)['score']) > s[i]).sum()) + 1
    return dict(phone=place(phone(a, random.Random(f'{i}x'))), other=place(b) if cut(a)[1] and cut(b)[1] else None)


def main():
    rows = [json.loads(l) for l in open(f'{RAW}/built/picked.jsonl', encoding='utf-8')]; ids = {r['id']: i for i, r in enumerate(rows)}
    jobs = [(ids[k], rows[ids[k]]['path'], p) for k, p in json.load(open(f'{RAW}/built/second.json')).items() if k in ids][1::2]
    with Pool(4, start) as pool: R = pool.map(sit, jobs, chunksize=10)
    out = {}
    for k in ('phone', 'other'):
        r = np.array([x[k] for x in R if x[k]]); out[k] = dict(n=len(r), top1=round(float(np.mean(r <= 1)), 3), top10=round(float(np.mean(r <= 10)), 3)); print(k, out[k])
    json.dump(out, open(f'{RAW}/built/result-photos.json', 'w'))


if __name__ == '__main__': main()
