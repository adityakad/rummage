"""The search itself.

Every product gets a mark from each judge, and the marks are added up:

    words     does it contain the words? (keywords, after fixing typos)
    meaning   does it mean the same thing? ("couch" finds sofas)
    look      does its photo look like the words, the photo or the drawing?

How much each judge counts was tuned on practice searches, never on the exam (see exam/).
"""
import json
import os
import re
from collections import Counter

import numpy as np
from PIL import Image

from .keywords import Keywords
from .models import Looker, Reader, unit
from .words import Fixer, stem, terms

NOT = re.compile(r"\b(?:without|not|no|non|except)\s+(?:a |an |the |any )?([a-z]+)")
COLORS = {stem(w) for w in 'black white grey gray silver gold red blue navy green yellow orange pink purple brown beige tan cream ivory teal multicolor'.split()}
WEIGHTS = dict(words=.6, meaning=.65, look=.15)


def even(x):
    """Put a judge's marks on one scale: 0 is a typical product, 1 is the best one."""
    mid = float(np.median(x))
    return np.clip((x - mid) / max(float(x.max()) - mid, 1e-6), 0, 1)


def thicker(picture, by):
    """Every pixel becomes the darkest one within a few steps, so thin pen lines get thick."""
    x = np.asarray(picture)
    for axis in (0, 1):
        wide = np.pad(x, [(by, by) if a == axis else (0, 0) for a in range(x.ndim)], mode='edge')
        many = x.shape[axis]; part = lambda i: wide[i:i + many] if axis == 0 else wide[:, i:i + many]
        x = part(0).copy()
        for i in range(1, 2 * by + 1): np.minimum(x, part(i), out=x)      # one step at a time, to need little memory
    return Image.fromarray(x)


class Shop:
    CHANGE = 1.0          # in "like this, but red": how hard "red" pulls,
    CLOSE = 100           # and how many of the nearest products it may choose from

    def __init__(self, folder, weights=None):
        load = lambda f: json.load(open(os.path.join(folder, f), encoding='utf-8'))
        self.products, self.kinds, self.drawable = load('products.json'), load('kinds.json'), load('drawable.json')
        v = np.load(os.path.join(folder, 'vectors.npz'))
        self.meaning, self.looks = v['meaning'].astype(np.float32), v['looks'].astype(np.float32)
        self.mid, self.turn, self.words_mid, self.drawn = v['mid'], v['turn'], v['words_mid'], v['drawn']
        k = np.load(os.path.join(folder, 'keywords.npz'))
        self.keywords = Keywords({w: i for i, w in enumerate(load('vocab.json'))}, k['start'], k['doc'], k['weight'], len(self.products))
        w = load('typed.json'); self.fix = Fixer(w['count'], w['pairs'])
        self.twin = [self.family(p) for p in self.products]
        self.versions = Counter(self.twin)
        self.read, self.look, self.w = Reader(), Looker(), dict(WEIGHTS, **(weights or {}))

    @staticmethod
    def family(p):
        """The same for a mug in red and the same mug in blue."""
        color = set(terms(p['c'])); name = [t for t in terms(p['n']) if t.isalpha() and len(t) > 1 and t not in color and t not in COLORS]
        return p['k'], ' '.join(name[:7])

    def look_of(self, words):
        """Where a product that looks like these words would be."""
        return unit((self.look.words(f'a photo of {words}') - self.words_mid) @ self.turn)

    def by_words(self, text, fixed):
        """Keyword marks. If a typo was fixed, both spellings count, in case the fix was wrong."""
        wanted, typed = terms(NOT.sub(' ', fixed)), terms(NOT.sub(' ', text))
        s = self.keywords(wanted)
        return s if wanted == typed else np.maximum(s, self.keywords(typed))

    def unwanted(self, fixed, order):
        """"chair without wheels": push down the ones whose name says wheels, unless it says "without wheels" too."""
        no = {stem(w) for w in NOT.findall(fixed)}
        if not no: return order
        def has(i):
            name = self.products[i]['n'].lower()
            return bool(no & set(terms(NOT.sub(' ', name)))) and not no & {stem(w) for w in NOT.findall(name)}
        return np.array(sorted(order, key=has))          # sorting is stable, so the rest keep their order

    def best(self, s, n):
        """The first n, folding each family into its best one."""
        top = np.argpartition(-s, n * 5)[:n * 5]; seen, out = set(), []
        for i in top[np.argsort(-s[top], kind='stable')]:
            if self.twin[i] not in seen: seen.add(self.twin[i]); out.append(i)
        return np.array(out[:n])

    def search(self, text, n=24, fix=True):
        text = text.lower(); fixed, changed = self.fix(text) if fix else (text, [])
        marks = dict(words=self.by_words(text, fixed), meaning=even(self.meaning @ self.read([fixed])[0]))
        if self.w['look']: marks['look'] = even(self.looks @ self.look_of(fixed))
        s = sum(self.w[k] * m for k, m in marks.items())
        return dict(order=self.unwanted(fixed, self.best(s, n + 16))[:n], score=s, marks=marks, fixed=fixed, changed=changed)

    def see(self, photo, but='', n=24):
        """Find what looks like a photo, or like the photo with a change: "but red"."""
        v = unit((self.look.photos([photo])[0] - self.mid) @ self.turn)
        if not but: return self.alike(v, '', n)
        near = self.best(self.looks @ v, 5)                              # what these are is probably what the photo is
        return self.alike(v, but, n, kin=self.meaning @ unit(self.meaning[near].mean(0)))

    def like(self, i, but='', n=24):
        return self.alike(self.looks[i], but, n, skip=i, kin=self.meaning @ self.meaning[i])

    def alike(self, v, but, n, skip=None, kin=None):
        fixed, changed = self.fix(but.lower()) if but else ('', [])
        s = self.looks @ v; marks = dict(look=np.clip(s, 0, 1))
        if kin is not None:                                              # for a product, its name says what it is too
            for x in (s, kin) if skip is not None else (): x[skip] = np.partition(x, -2)[-2]         # it's a perfect match for itself, which would squash the rest
            s = .5 * even(s) + .5 * even(kin); marks['meaning'] = even(kin)
        if fixed:
            far = s < np.partition(s, -self.CLOSE)[-self.CLOSE]
            word = self.keywords(terms(fixed)); marks['words'] = even(word) if word.any() else word
            s = even(s) + self.CHANGE * (.5 * even(self.looks @ self.look_of(fixed)) + .35 * marks['words']) - 9 * far
        if skip is not None: s = s.copy(); s[skip] = -9
        order = self.best(s, n)
        if skip is not None and not fixed:                               # its other versions first, then the rest
            kin = sorted((i for i, t in enumerate(self.twin) if t == self.twin[skip] and i != skip), key=lambda i: -s[i])[:12]
            order = np.array(kin + [i for i in order if self.twin[i] != self.twin[skip]])[:n]
        return dict(order=order, score=s, marks=marks, fixed=fixed, changed=changed)

    def drawing(self, picture, n=24):
        """Guess what it's a drawing of, then look for that, favouring the ones shaped like the drawing."""
        v = unit(self.look.photos([picture, thicker(picture, 2), thicker(picture, 4)]).sum(0))      # thin, thicker, thickest
        sure = self.drawn @ v; o = np.argsort(-sure); p = np.exp((sure[o[:5]] - sure[o[0]]) * 60); guess = [self.drawable[i] for i in o[:5]]
        s = sum(share * (.5 * self.by_words(self.drawable[i], self.drawable[i]) + .7 * even(self.meaning @ self.read([self.drawable[i]])[0])) for i, share in zip(o[:3], p[:3] / p[:3].sum()))
        shape = even(self.looks @ unit((v - self.mid) @ self.turn)); s = s + .45 * shape
        return dict(order=self.best(s, n), score=s, marks=dict(look=shape), fixed=guess[0], changed=[], guess=guess)
