import io
import os
import sys

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from rummage import server
from rummage.words import terms


@pytest.fixture(scope='module')
def web():
    with TestClient(server.app) as c: yield c


@pytest.fixture(autouse=True)
def fresh(): server.hits.clear()


@pytest.fixture
def shop(web): return server.shop


def names(r, shop, n=6): return [shop.products[i]['n'].lower() for i in r['order'][:n]]


def photo(web, i):
    im = Image.open(io.BytesIO(web.get(f'/photo/{i}.webp').content)).convert('RGBA')
    side = max(im.size) + 20; sheet = Image.new('RGB', (side, side), 'white'); sheet.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im); return sheet


def sent(im, kind='JPEG'):
    b = io.BytesIO(); im.save(b, kind); return b.getvalue()


# ------------------------------------------------------------------ the data fits together
def test_every_product_has_its_vectors_and_its_picture(shop):
    n = len(shop.products)
    assert n == len(shop.meaning) == len(shop.looks) == len(server.spots) == 20167
    assert len({p['id'] for p in shop.products}) == n
    assert np.allclose(np.linalg.norm(shop.looks, axis=1), 1, atol=.01)


# ------------------------------------------------------------------ typing
@pytest.mark.parametrize('typed, meant', [('surge peotector', 'surge protector'), ('matress topper', 'mattress topper'), ('desk with drawrs', 'desk with drawers'), ('white fold dianobd earribgs', 'white fold diamond earrings')])
def test_typos_are_fixed(shop, typed, meant): assert shop.fix(typed)[0] == meant


@pytest.mark.parametrize('right', ['red handbag', 'man cave', 'cash box', 'usb c hub', '10w40 oil', 'couch for a small flat', 'stop my cat scratching the sofa'])
def test_good_spelling_is_left_alone(shop, right): assert shop.fix(right) == (right, [])


def test_a_typo_finds_the_same_things(shop):
    a, b = shop.search('surge protector'), shop.search('surge peotector')
    assert len(set(a['order'][:10]) & set(b['order'][:10])) >= 9


def test_you_can_insist_on_your_spelling(shop):
    r = shop.search('surge peotector', fix=False); assert r['fixed'] == 'surge peotector' and not r['changed']


def test_other_words_for_the_same_thing(shop):
    assert all('sofa' in n or 'couch' in n or 'loveseat' in n or 'sectional' in n for n in names(shop.search('settee couch'), shop, 4))
    assert sum('scratch' in n for n in names(shop.search('stop my cat scratching the sofa'), shop)) >= 4


def test_without_means_without(shop):
    for n in names(shop.search('office chair without arms'), shop, 5): assert 'arms' not in terms(n) and 'arm' not in terms(n) or 'armless' in n or 'without' in n


def test_versions_are_folded_but_not_lost(shop):
    r = shop.search('womens running shoes', 24); assert len({shop.twin[i] for i in r['order']}) == len(r['order'])
    i = max(r['order'], key=lambda i: shop.versions[shop.twin[i]]); assert shop.versions[shop.twin[i]] > 1
    more = min(shop.versions[shop.twin[i]] - 1, 12); found = shop.like(i)['order']; assert i not in found          # clicking it opens them
    assert all(shop.twin[k] == shop.twin[i] for k in found[:more]) and len(set(found)) == len(found) == 24


@pytest.mark.parametrize('q', ['a', '???', '😀', 'zzzzqqqq', "'; drop table", 'x' * 120, 'без', '12 12 12'])
def test_odd_searches_still_answer(web, q):
    r = web.get('/api/search', params=dict(q=q)); assert r.status_code == 200 and len(r.json()['cards']) == 24


# ------------------------------------------------------------------ photos and drawings
def test_a_photo_finds_its_own_product(web, shop):
    found = 0
    for i in range(400, 20000, 980): s = shop.see(photo(web, i))['score']; found += (s > s[i]).sum() < 10
    assert found >= 19                                    # out of 20


def test_like_this_but_red(shop):
    i = next(k for k, p in enumerate(shop.products) if 'Camping Chair' in p['n']); plain, red = shop.like(i), shop.like(i, 'red')
    assert i not in plain['order'] and i not in red['order']
    assert all('chair' in n for n in names(plain, shop, 3))
    is_red = lambda k: 'red' in terms(shop.products[k]['n'] + ' ' + shop.products[k]['c'])
    assert sum(map(is_red, red['order'][:5])) >= 4 > sum(map(is_red, plain['order'][:5]))


def test_a_change_that_does_not_exist_stays_close(shop):
    i = next(k for k, p in enumerate(shop.products) if 'Premium Cat Scratching Post' in p['n'])      # there are no red ones
    assert all('cat' in n or 'pet' in n or 'scratch' in n for n in names(shop.like(i, 'red'), shop, 8))


def test_a_drawing_gets_a_guess(shop):
    im = Image.new('RGB', (260, 260), 'white'); d = ImageDraw.Draw(im); pen = dict(fill=(11, 42, 99), width=5)
    d.line([(100, 60), (160, 60), (185, 120), (75, 120), (100, 60)], **pen); d.line([(130, 120), (130, 200)], **pen); d.line([(95, 205), (165, 205)], **pen)
    r = shop.drawing(im); assert len(r['guess']) == 5 and any('lamp' in g for g in r['guess'][:2]); assert sum('lamp' in n for n in names(r, shop)) >= 3


# ------------------------------------------------------------------ the server
def test_page_and_pictures(web):
    assert 'Rummage' in web.get('/').text
    for f in ('app.js', 'scene.js', 'style.css', 'heap.webp', 'heap.json', 'exam.json', 'icon.svg'): assert web.get('/' + f).status_code == 200, f
    r = web.get('/photo/5.webp'); assert r.headers['content-type'] == 'image/webp' and 'immutable' in r.headers['cache-control'] and Image.open(io.BytesIO(r.content)).width <= 216
    assert web.get('/photo/20167.webp').status_code == 404 and web.get('/photo/-1.webp').status_code in (404, 422)
    assert "frame-ancestors 'none'" in web.get('/').headers['content-security-policy']


def test_bad_questions_get_plain_answers(web):
    assert web.get('/api/search', params=dict(q='  ')).status_code == 422
    assert web.get('/api/search', params=dict(q='x' * 121)).status_code == 422
    assert web.get('/api/like/99999').status_code == 404
    assert web.post('/api/photo', content=b'not a photo').status_code == 415
    assert web.post('/api/photo', content=b'x' * 700_000).status_code == 413
    assert web.post('/api/photo', content=sent(Image.new('RGB', (9000, 9000)), 'PNG')).status_code == 415       # small file, enormous picture


def test_a_photo_over_the_web(web):
    r = web.post('/api/photo', content=sent(photo(web, 5))).json(); assert len(r['cards']) == 24 and r['guess'] is None
    assert len(web.post('/api/photo?drawing=true', content=sent(photo(web, 5))).json()['guess']) == 5


def test_nobody_can_hog_it(web):
    codes = [web.get('/api/old', params=dict(q='lamp')).status_code for _ in range(server.PER_MINUTE['old'] + 1)]; assert codes[-1] == 429 and set(codes[:-1]) == {200}
    assert web.get('/api/search', params=dict(q='lamp')).status_code == 200


def test_the_old_recipe_adds_up(web):
    from rummage.old import Old
    o = Old(['red chair', 'blue chair', 'red lamp shade']); s = o('red chair', np.zeros(3))
    assert s[0] == pytest.approx(.6) and s[0] > s[1] > 0 and s[2] > 0 and o('zebra', np.zeros(3)).max() < .15
