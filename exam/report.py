"""Put the exam results on the page (web/exam.json)."""
import json, os

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); RAW = os.environ.get('RUMMAGE_RAW', 'raw')
OLD, NEW, PHOTO = '#8fa3c7', '#145abe', '#f07814'


def main():
    e = json.load(open(f'{RAW}/built/result-exam.json'))['scores']; p = json.load(open(f'{RAW}/built/result-photos.json'))
    pair = lambda k: [dict(name='Old search', v=round(100 * e[k]['old']['top10'], 1), c=OLD), dict(name='Rummage', v=round(100 * e[k]['rummage']['top10'], 1), c=NEW)]
    one = lambda k: [dict(name='Rummage', v=round(100 * p[k]['top10'], 1), c=PHOTO)]
    json.dump(dict(groups=[dict(name=f"{e['q']['n']} searches, as people typed them", bars=pair('q')), dict(name=f"{e['typo']['n']} of them with a typo added", bars=pair('typo')),
                           dict(name=f"{p['phone']['n']} product photos, made to look like phone pictures", bars=one('phone')),
                           dict(name=f"{p['other']['n']} completely different photos of the same product", bars=one('other'))]), open(f'{HERE}/web/exam.json', 'w', newline='\n'), indent=1)
    return e, p


if __name__ == '__main__': main()
