"""Pick a varied catalogue out of Amazon's 147,702 open listings.

More than half of them are phone cases and many are the same thing in another size, so:
one listing per photo and per name, a limit on each kind of product, and every product that
shoppers' searches were scored against is kept.
"""
import collections, csv, gzip, io, json, os, random, re
import pyarrow.parquet as pq

RAW = os.environ.get('RUMMAGE_RAW', 'raw')
HERE = os.path.join(os.path.dirname(__file__), '..')
PER_KIND = 260
SHOPS = ['amazon.com', 'amazon.ca', 'amazon.co.uk', 'amazon.com.au', 'fresh.amazon.com', 'wholefoodsmarket.com',
         'primenow.amazon.com', 'amazon.in', 'amazon.sg', 'amazon.ae']
SIZE = re.compile(r"(?i)\b(size|us|uk|eu|w|m|wide|narrow|small|medium|large|x-?large|xx-?large|pack of|count|inch(es)?|cm|mm|"
                  r"feet|foot|ft|lbs?|oz|ounces?|pounds?|\d+(\.\d+)?)\b|[^a-z ]")


NOT_HERE = re.compile(r'(?i)personal lubricant|lubricating jelly|vaginal|condom|feminine wash')   # it's a public demo


def family(name):
    """The name without sizes and numbers, so 'Boot, Size 7' and 'Boot, Size 8' are one product."""
    return ' '.join(SIZE.sub(' ', name.lower()).split())


def main():
    rows = [json.loads(l) for l in open(f'{RAW}/abo/slim.jsonl', encoding='utf-8')]
    judged = set(pq.read_table(f'{RAW}/esci/overlap.parquet', columns=['product_id']).column(0).to_pylist())
    size = {}
    for r in csv.DictReader(io.TextIOWrapper(gzip.open(f'{RAW}/abo/images.csv.gz'), encoding='utf-8')):
        size[r['image_id']] = (r['path'], int(r['width']), int(r['height']))
    rows = [r for r in rows if r['image'] in size and r['domain'] in SHOPS or r['id'] in judged]
    random.Random(7).shuffle(rows)
    rows.sort(key=lambda r: (r['id'] not in judged, SHOPS.index(r['domain']) if r['domain'] in SHOPS else 99))

    keep, alias, by_image, by_family, kinds = [], {}, {}, {}, collections.Counter()
    kept = set()
    for r in rows:
        if r['id'] in kept: continue              # the same product, listed in another country
        name = r['item_name'][0]
        fam = (r['type'], family(name), (r['color'] or [''])[0].lower())
        twin = by_image.get(r['image']) or by_family.get(fam)
        if twin:
            alias[r['id']] = twin                 # the same thing in another size: point at the one we kept
            continue
        if r['id'] in alias or r['image'] not in size or NOT_HERE.search(name): continue
        ascii_share = sum(c < '\u0250' for c in name) / len(name)
        if r['id'] not in judged and (kinds[r['type']] >= PER_KIND or ascii_share < .95 or len(name) < 8): continue
        kinds[r['type']] += 1; kept.add(r['id'])
        by_image[r['image']] = by_family[fam] = r['id']
        keep.append(dict(r, path=size[r['image']][0], extra=[size[i][0] for i in r['images'] if i in size][:3]))
    os.makedirs(f'{RAW}/built', exist_ok=True)
    json.dump(alias, open(f'{RAW}/built/alias.json', 'w'))
    with open(f'{RAW}/built/picked.jsonl', 'w', encoding='utf-8') as f:
        for r in keep: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(len(keep), 'products,', len(kinds), 'kinds,', len(judged), 'judged ids ->', len({alias.get(j, j) for j in judged}), 'products')
    print(kinds.most_common(25), '\n', sum(1 for r in keep if r['extra']), 'have a second photo')
    return keep


if __name__ == '__main__':
    main()
