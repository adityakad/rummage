"""Write everything the website needs: data/ for the server, and web/heap.* for the pile of X-rayed things."""
import collections, io, json, os, random, re, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); RAW = os.environ.get('RUMMAGE_RAW', 'raw')
os.environ.setdefault('RUMMAGE_MODELS', f'{RAW}/models'); sys.path[:0] = [HERE, os.path.dirname(os.path.abspath(__file__))]
from cutout import cut
from tone import tone
from rummage.keywords import Keywords
from rummage.models import Looker, unit
from rummage.words import split

SIZE, PACKS, SHORT = 216, 5, 256       # pixels, files, numbers kept per photo


def spread(r):
    """The words each part of the keyword search sees."""
    return dict(name=r['item_name'][0], kind=r['type'].replace('_', ' '), color=' '.join(r['color'][:1]), brand=' '.join(r['brand'][:1]),
                extra=' '.join(r['item_keywords'][:20] + r['bullet_point'][:5] + r['material'][:2]))


def one(path):
    im, whole = cut(Image.open(f'{RAW}/photos/{path}'), SIZE)
    im = im.convert('RGBA'); im.thumbnail((SIZE, SIZE), Image.LANCZOS); b = io.BytesIO(); im.save(b, 'WEBP', quality=50, alpha_quality=40, method=6)
    a = np.asarray(im, np.float32); full = a[..., 3] > 128
    return b.getvalue(), im.width, im.height, whole, float(a[..., :3][full].mean()) if full.any() else 255., float(full.mean())


def heap(rows, shots):
    """A sheet of 110 good-looking, different things for the pile on the first screen."""
    pick, seen = [], collections.Counter(); order = list(range(len(rows))); random.Random(21).shuffle(order)
    for i in order:
        s, k = shots[i], rows[i]['type']; t = tone(k, rows[i]['item_name'][0])
        if s[3] and .3 < s[1] / s[2] < 3.2 and 40 < s[4] < 205 and s[5] > .3 and not seen[k] and seen[t] < (46, 38, 26)[t]: pick.append(i); seen[k] += 1; seen[t] += 1
        if len(pick) == 110: break
    pics = sorted(((i, Image.open(io.BytesIO(shots[i][0]))) for i in pick), key=lambda p: -p[1].height)
    x = y = low = 0; put = []
    for i, im in pics:
        if x + im.width > 2048: x, y, low = 0, y + low + 2, 0
        put.append((i, im, x, y)); x += im.width + 2; low = max(low, im.height)
    sheet = Image.new('RGBA', (2048, y + low))
    for _, im, x, y in put: sheet.paste(im, (x, y))
    sheet.save(f'{HERE}/web/heap.webp', quality=62, alpha_quality=60, method=6)
    return [[i, x, y, im.width, im.height, tone(rows[i]['type'], rows[i]['item_name'][0])] for i, im, x, y in put]


def main():
    rows = [json.loads(l) for l in open(f'{RAW}/built/picked.jsonl', encoding='utf-8')]; data = f'{HERE}/data'; os.makedirs(data, exist_ok=True)
    say = lambda f, x: json.dump(x, open(f, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, separators=(',', ':'))
    with Pool(6) as pool: shots = pool.map(one, [r['path'] for r in rows], chunksize=64)
    each = -(-len(rows) // PACKS); spots = []
    for p in range(PACKS):
        with open(f'{data}/photos-{p}.bin', 'wb') as f:
            for s in shots[p * each:(p + 1) * each]: spots.append((p, f.tell(), len(s[0]))); f.write(s[0])
    np.save(f'{data}/photos.npy', np.array(spots, np.int32))

    kinds = sorted({r['type'] for r in rows}); num = {k: i for i, k in enumerate(kinds)}; say(f'{data}/kinds.json', [k.replace('_', ' ').capitalize() for k in kinds])
    say(f'{data}/products.json', [dict(id=r['id'], n=r['item_name'][0][:220], k=num[r['type']], c=(r['color'] or [''])[0][:40], b=(r['brand'] or [''])[0][:40], s=[s[1], s[2]], x=tone(r['type'], r['item_name'][0]),
                                       t=[b[:200] for b in r['bullet_point'][:2]]) for r, s in zip(rows, shots)])
    say(f'{HERE}/web/heap.json', heap(rows, shots))

    names, about, looks = (np.load(f'{RAW}/built/{f}.npy') for f in ('names', 'about', 'looks'))
    # Photos on white all look a bit alike to the model. Spreading them out evenly makes the differences count, and half the numbers are enough.
    mid = looks.mean(0); w, turn = np.linalg.eigh(np.cov((looks - mid).T)); o = np.argsort(-w)[:SHORT]; turn = turn[:, o] / np.sqrt(w[o] + w.mean())
    look = Looker(4); things = open(f'{HERE}/build/drawable.txt', encoding='utf-8').read().split('\n'); things = [t for t in things if t]
    say_words = np.stack([look.words('a photo of a ' + k.replace('_', ' ').lower()) for k in kinds]).mean(0)
    drawn = np.stack([look.words(f'a simple line drawing of a {t}') for t in things]); say(f'{data}/drawable.json', things)
    np.savez(f'{data}/vectors.npz', meaning=(.8 * names + .2 * about).astype(np.float16), looks=unit((looks - mid) @ turn).astype(np.float16),       # adding scores is the same as adding vectors
             mid=mid.astype(np.float32), turn=turn.astype(np.float32), words_mid=say_words.astype(np.float32), drawn=drawn.astype(np.float32))

    k = Keywords.build([spread(r) for r in rows]); say(f'{data}/vocab.json', list(k.vocab)); np.savez_compressed(f'{data}/keywords.npz', start=k.start, doc=k.doc, weight=k.weight)
    count, pairs = (collections.Counter(json.load(open(f'{RAW}/built/{f}.json'))) for f in ('typed', 'typed_pairs'))
    for r in rows:
        w = split(r['item_name'][0]); count.update(set(w) | set(split(' '.join(r['brand'][:1] + r['color'][:1]))))
        pairs.update({' '.join(p) for p in zip(w, w[1:]) if p[0].isalpha() and p[1].isalpha()})
    say(f'{data}/typed.json', dict(count={w: c for w, c in count.items() if c > 2 and w.isalpha()}, pairs={w: c for w, c in pairs.items() if c > 1}))
    print(len(rows), 'products,', sum(s[3] for s in shots), 'cut out;', {f: round(os.path.getsize(f'{data}/{f}') / 1e6, 1) for f in sorted(os.listdir(data))}, 'heap', os.path.getsize(f'{HERE}/web/heap.webp') // 1000, 'KB')


if __name__ == '__main__': main()
