"""Fetch one photo of each product, and a second one of 1,200 products to test photo search with."""
import json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor
import httpx

RAW = os.environ.get('RUMMAGE_RAW', 'raw')
FROM = 'https://amazon-berkeley-objects.s3.amazonaws.com/images/small/'


def main():
    rows = [json.loads(l) for l in open(f'{RAW}/built/picked.jsonl', encoding='utf-8')]
    seconds = random.Random(11).sample([r for r in rows if r['extra']], 1200)
    json.dump({r['id']: r['extra'][0] for r in seconds}, open(f'{RAW}/built/second.json', 'w'))
    want = {r['path'] for r in rows} | {r['extra'][0] for r in seconds}
    todo = [p for p in sorted(want) if not os.path.exists(f'{RAW}/photos/{p}')]
    for p in todo: os.makedirs(os.path.dirname(f'{RAW}/photos/{p}'), exist_ok=True)
    start, failed = time.time(), []
    with httpx.Client(timeout=30, limits=httpx.Limits(max_connections=48)) as web:
        def one(p):
            for _ in range(3):
                try:
                    r = web.get(FROM + p)
                    if r.status_code == 200:
                        with open(f'{RAW}/photos/{p}', 'wb') as f: f.write(r.content)
                        return len(r.content)
                except httpx.HTTPError: time.sleep(.5)
            failed.append(p); return 0
        with ThreadPoolExecutor(48) as pool: total = sum(pool.map(one, todo))
    print(len(want), 'wanted,', len(todo), 'fetched,', round(total / 1e6), 'MB,', len(failed), 'failed', failed[:5], round(time.time() - start), 's')


if __name__ == '__main__':
    main()
