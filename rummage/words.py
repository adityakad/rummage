"""Splitting words, and fixing typos.

The fixer learned its words from two places: this shop's own products, and about 75,000 searches real
shoppers typed. A word is only changed when a similar one is far more common. "necalce" becomes
"necklace", but "swiffer" stays, because plenty of people type it on purpose.
"""
import math
import re

import numpy as np

WORD = re.compile(r"[a-z]+|\d+(?:\.\d+)?")
SMALL = set('a an and at by for from in is it its of on or per the this to with your'.split())
KEYS = {c: (x + y * .3, y) for y, row in enumerate(('qwertyuiop', 'asdfghjkl', 'zxcvbnm')) for x, c in enumerate(row)}


def split(text):
    text = text.lower().replace('’', "'").replace("'s", '').replace("'", '')
    text = re.sub(r'(?<=\d),(?=\d{3})', '', text)
    text = re.sub(r'\b0(?=[a-z]{3})', 'o', text)          # "0ffice"
    return WORD.findall(text)


def stem(w):
    """Only plurals. "boxes" and "box" should meet; "ring" and "rings" too, but never "ring" and "r"."""
    if len(w) > 4 and w.endswith('ies'): return w[:-3] + 'y'
    if len(w) > 4 and w.endswith(('ches', 'shes', 'xes', 'sses', 'zes')): return w[:-2]
    if len(w) > 3 and w.endswith('s') and not w.endswith(('ss', 'us', 'is')): return w[:-1]
    return w


def terms(text):
    return [stem(w) for w in split(text) if w not in SMALL]


def slip(a, b, most=2):
    """How big a slip of the fingers turns b into a: swaps, doubles and neighbouring keys are small ones."""
    if abs(len(a) - len(b)) > most: return 9
    before2, before = None, [j * 1.0 for j in range(len(b) + 1)]
    for i, x in enumerate(a, 1):
        now = [i * 1.0]
        for j, y in enumerate(b, 1):
            if x == y: change = 0
            else:
                p, q = KEYS.get(x), KEYS.get(y)
                near = p and q and abs(p[0] - q[0]) <= 1.35 and abs(p[1] - q[1]) <= 1
                change = .8 if near or (x in 'aeiou' and y in 'aeiou') else 1.1
            extra = .7 if i > 1 and a[i - 2] == x else 1      # a letter typed twice
            missed = .7 if j > 1 and b[j - 2] == y else .9    # a double letter typed once
            best = min(before[j - 1] + change, before[j] + extra, now[j - 1] + missed)
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y: best = min(best, before2[j - 2] + .7)
            now.append(best)
        before2, before = before, now
    return before[-1] + (.5 if a[0] != b[0] else 0)           # people rarely get the first letter wrong


class Fixer:
    SURE, KNOWN, SLIP, PAIR = 0.8, 1.6, 2.1, 1.0   # how much commoner the right word must be, trust in common words, cost of a slip, pull of neighbours

    def __init__(self, count, pairs=None):
        """count: how often each word was seen. pairs: how often two words were seen side by side."""
        self.count, self.pairs = count, pairs or {}
        self.words = [w for w in count if len(w) > 2]
        self.letters = np.stack([self.tally(w) for w in self.words]); self.long = self.letters.sum(1)

    @staticmethod
    def tally(w):
        return np.bincount([ord(c) - 97 for c in w], minlength=26).astype(np.int8)

    def near(self, w):
        """Words with nearly the same letters first, which is quick, then a careful look at those."""
        n = 1 if len(w) < 5 else 2
        gap = np.abs(self.letters - self.tally(w)).sum(1); most = 1.15 if len(w) < 5 else 1.4 if len(w) < 7 else 2.05
        close = np.flatnonzero((gap <= 2 * n) & (np.abs(self.long - len(w)) <= n))
        return [(c, d) for c in (self.words[i] for i in close) if stem(c) != stem(w) and (d := slip(w, c)) <= most]

    def beside(self, before, w, after):
        return self.PAIR * math.log(1 + self.pairs.get(f'{before} {w}', 0) + self.pairs.get(f'{w} {after}', 0))

    def word(self, w, before='', after=''):
        if not 3 < len(w) < 25 or not re.fullmatch('[a-z]+', w): return w
        seen = self.count.get(w, 0)
        best, top = w, math.log(seen + .5) + self.SURE + (2.5 if len(w) == 4 and seen else 0) + self.KNOWN * math.log(1 + seen / 10) + self.beside(before, w, after)
        for c, d in self.near(w):
            s = math.log(self.count[c] + .5) - self.SLIP * d + self.beside(before, c, after)
            if s > top: best, top = c, s
        if best == w and seen < 3:                            # "laptopbag"
            cuts = [(min(self.count.get(w[:i], 0), self.count.get(w[i:], 0)), i) for i in range(3, len(w) - 2)]
            if cuts and max(cuts)[0] >= 40: i = max(cuts)[1]; best = f'{w[:i]} {w[i:]}'
        return best

    def __call__(self, text):
        """Returns the text with its typos fixed, and a list of what changed."""
        t = re.sub(r"(\w)['’]s\b", r'\1s', re.sub(r'\b0(?=[a-z]{3})', 'o', text.lower()))
        parts = re.split(r'([a-z]+)', t); at = range(1, len(parts), 2); changed = []; was = parts[:]
        for i in at:
            f = self.word(was[i], parts[i - 2] if i > 1 else '', was[i + 2] if i + 2 < len(was) else '')
            if f != was[i]: changed.append((was[i], f)); parts[i] = f
        return ''.join(parts), changed
