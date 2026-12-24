"""Turn every product's words and photo into numbers, once, ahead of time. Safe to stop and restart."""
import json, os, sys, time
import numpy as np
from PIL import Image

RAW = os.environ.get('RUMMAGE_RAW', 'raw')
os.environ.setdefault('RUMMAGE_MODELS', f'{RAW}/models')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from rummage.models import Looker, Reader


def in_steps(name, items, step, work):
    folder = f'{RAW}/built/{name}'; os.makedirs(folder, exist_ok=True); start = time.time()
    for i in range(0, len(items), step):
        f = f'{folder}/{i:06}.npy'
        if not os.path.exists(f): np.save(f, work(items[i:i + step]))
    out = np.concatenate([np.load(f'{folder}/{i:06}.npy') for i in range(0, len(items), step)])
    np.save(f'{RAW}/built/{name}.npy', out); print(name, out.shape, round(time.time() - start), 's', flush=True)


def kind(r): return r['type'].replace('_', ' ').lower()


def main(which, threads=4):
    rows = [json.loads(l) for l in open(f'{RAW}/built/picked.jsonl', encoding='utf-8')]
    if which == 'words':
        read = Reader(threads)
        def batch(rs):
            out = []
            for i in range(0, len(rs), 32): out.append(read(rs[i:i + 32]))
            return np.concatenate(out)
        in_steps('names', [r['item_name'][0] for r in rows], 512, batch)
        in_steps('about', [f"{kind(r)}. {(r['color'] or [''])[0]} {' '.join(r['item_keywords'][:12])}. {' '.join(r['bullet_point'][:3])}"[:500] for r in rows], 512, batch)
    else:
        look = Looker(threads)
        open_ = lambda p: Image.open(f'{RAW}/photos/{p}')
        def batch(ps): return np.concatenate([look.photos([open_(p) for p in ps[i:i + 16]]) for i in range(0, len(ps), 16)])
        in_steps('looks', [r['path'] for r in rows], 256, batch)


if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4)
