"""Take the exam: how often is a product that people judged to be exactly right among the first ten?

    python exam/run.py practice        for tuning
    python exam/run.py exam            for reporting

People only judged a few products per search, so plenty of other good answers go uncounted. Read the
scores as a minimum, and as a fair race between the methods, since all of them are marked the same way.
"""
import json, os, sys, time
from multiprocessing import Pool
import numpy as np

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); RAW = os.environ.get('RUMMAGE_RAW', 'raw')
os.environ.setdefault('RUMMAGE_MODELS', f'{RAW}/models'); sys.path.insert(0, HERE)


def start():
    global shop, old, ids, terms
    from rummage.words import terms
    from rummage.old import Old
    from rummage.shop import Shop
    shop = Shop(f'{HERE}/data'); old = Old([p['n'] for p in shop.products]); ids = {p['id']: i for i, p in enumerate(shop.products)}


def sit(x):
    out, right = {}, [ids[i] for i in x['right']]; place = lambda s: int((s > max(s[i] for i in right)).sum()) + 1
    for way in ('q', 'typo'):
        q = x[way]
        if not q: continue
        plain = shop.meaning @ shop.read([q])[0]; r = shop.search(q)
        out[way] = dict(old=place(old(q, plain)), words=place(shop.keywords(terms(q)) + 1e-6 * plain),
                        meaning=place(plain), rummage=place(r['score']))
    return out


def main(which, every=1):
    q = json.load(open(f'{RAW}/built/{which}.json', encoding='utf-8'))[::every]; t = time.time()
    with Pool(5, start) as pool: R = pool.map(sit, q, chunksize=8)
    out = {}
    for way in ('q', 'typo'):
        for m in ('old', 'words', 'meaning', 'rummage'):
            r = np.array([x[way][m] for x in R if way in x])
            out.setdefault(way, {})[m] = dict(top1=round(float(np.mean(r <= 1)), 3), top10=round(float(np.mean(r <= 10)), 3), top24=round(float(np.mean(r <= 24)), 3), mrr=round(float(np.mean(1 / r)), 3)); n = len(r)
            print(f'{which:9} {way:5} {m:8} n={n}', out[way][m], flush=True)
        out[way]['n'] = n
    print(round(time.time() - t), 's'); return out, R


if __name__ == '__main__':
    out, R = main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    json.dump(dict(scores=out, places=R), open(f'{RAW}/built/result-{sys.argv[1]}.json', 'w'))
