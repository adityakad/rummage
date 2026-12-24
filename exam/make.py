"""Build the exam from searches real shoppers typed.

Amazon asked people to judge whether products matched searches (the Shopping Queries dataset). We keep the
searches whose judged-exact product is in our shop. The dataset's own "train" searches are for practice, and its
"test" searches are the real exam, used only to report scores.
"""
import collections, json, os, random, sys
import pandas as pd
import pyarrow.parquet as pq

RAW = os.environ.get('RUMMAGE_RAW', 'raw')
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from rummage.words import split, KEYS


def typo(q, rng):
    """One ordinary slip in the longest word: two letters swapped, one missed, one doubled or a neighbouring key."""
    words = q.split(); i = max(range(len(words)), key=lambda k: (words[k].isalpha(), len(words[k]))); w = words[i]
    if not w.isalpha() or not w.isascii() or len(w) < 5: return None
    for _ in range(20):
        k = rng.randrange(1, len(w) - 1); how = rng.choice(['swap', 'miss', 'double', 'near'])
        if how == 'swap': v = w[:k] + w[k + 1] + w[k] + w[k + 2:]
        elif how == 'miss': v = w[:k] + w[k + 1:]
        elif how == 'double': v = w[:k] + w[k] + w[k:]
        else:
            x = KEYS.get(w[k]); near = [c for c, p in KEYS.items() if x and c != w[k] and abs(p[0] - x[0]) <= 1.35 and abs(p[1] - x[1]) <= 1]
            v = w[:k] + rng.choice(near) + w[k + 1:]
        if v != w: words[i] = v; return ' '.join(words)


def main():
    shop = {json.loads(l)['id'] for l in open(f'{RAW}/built/picked.jsonl', encoding='utf-8')}
    alias = json.load(open(f'{RAW}/built/alias.json'))
    o = pd.read_parquet(f'{RAW}/esci/overlap.parquet'); o['p'] = o.product_id.map(lambda i: alias.get(i, i)); o = o[o.p.isin(shop)]
    rng, exam = random.Random(3), {'practice': [], 'exam': []}
    for (_, split_), g in o.groupby(['query_id', 'split']):
        q = ' '.join(g['query'].iloc[0].lower().split()); right = sorted(set(g.p[g.esci_label == 'E']))
        if right and split(q):
            exam['practice' if split_ == 'train' else 'exam'].append(dict(q=q, right=right, near=sorted(set(g.p[g.esci_label == 'S']) - set(right)), typo=typo(q, rng)))
    for k, v in exam.items():
        json.dump(v, open(f'{RAW}/built/{k}.json', 'w', encoding='utf-8'), ensure_ascii=False)
        print(k, len(v), 'searches,', sum(bool(x['typo']) for x in v), 'with a typo version;', [x['typo'] for x in v[:9]])
    # words people really type, counted only from the practice half
    t = pq.read_table(f'{RAW}/esci/examples.parquet', columns=['query', 'query_id', 'split'], filters=[('product_locale', '=', 'us'), ('split', '=', 'train')]).to_pandas().drop_duplicates('query_id')
    hidden = {x['q'] for x in exam['exam']}
    count = collections.Counter(w for q in t['query'] if ' '.join(q.lower().split()) not in hidden for w in split(q))
    pairs = collections.Counter(' '.join(p) for q in t['query'] if ' '.join(q.lower().split()) not in hidden for w in [split(q)] for p in zip(w, w[1:]))
    json.dump({k: v for k, v in pairs.items() if v > 1}, open(f'{RAW}/built/typed_pairs.json', 'w'))
    json.dump(count, open(f'{RAW}/built/typed.json', 'w')); print(len(t), 'practice searches,', len(count), 'different words', count.most_common(8))


if __name__ == '__main__': main()
