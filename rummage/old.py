"""The recipe the old search used, written again: 40% meaning, 30% spelling, 30% keywords, never tested.

It compared the search with every product name, one at a time. This version does the same sums for all the
products at once, or the exam would take hours. (The old one also used a bigger language model.)
"""
import collections
import math
import re
from array import array

import numpy as np


class Old:
    def __init__(self, names):
        self.names = [n.lower() for n in names]
        # spelling: rapidfuzz's token_sort_ratio, which sorts the words and compares letter by letter
        tidy = [' '.join(sorted(n.split())) for n in self.names]
        self.len = np.array([len(t) for t in tidy]); self.char = np.zeros((self.len.max(), len(tidy)), np.uint16)
        for i, t in enumerate(tidy): self.char[:len(t), i] = [min(ord(c), 65535) for c in t]
        # keywords: TF-IDF on single words and pairs, kept as three long lists: which word, which product, how much it counts
        word, doc, much = array('q'), array('i'), array('f')
        for i, n in enumerate(self.names):
            for g, c in collections.Counter(self.grams(n)).items(): word.append(hash(g)); doc.append(i); much.append(c)
        order = np.argsort(np.array(word), kind='stable'); self.word, self.start = np.unique(np.array(word)[order], return_index=True)
        self.doc = np.array(doc)[order]; self.start = np.append(self.start, len(order)); many = np.diff(self.start)
        self.idf = np.log((1 + len(names)) / (1 + many)) + 1; self.much = (np.array(much)[order] * np.repeat(self.idf, many)).astype(np.float32)
        self.much /= np.sqrt(np.bincount(self.doc, self.much.astype(float) ** 2, len(names)))[self.doc]

    @staticmethod
    def grams(t):
        w = re.findall(r'\b\w\w+\b', t); return w + [f'{a} {b}' for a, b in zip(w, w[1:])]

    def spelling(self, q):
        q = ' '.join(sorted(q.lower().split()))[:64]; full = np.uint64((1 << len(q)) - 1); at = collections.defaultdict(int)
        for i, c in enumerate(q): at[ord(c)] |= 1 << i
        table = np.zeros(65536, np.uint64)
        for c, m in at.items(): table[min(c, 65535)] = m
        s = np.full(self.char.shape[1], full, np.uint64)          # longest common subsequence, 64 letters at a time
        for row in self.char:
            u = s & table[row]; s = (s + u) | (s - u)
        s = ~s & full; same = np.zeros(len(s))
        for i in range(len(q)): same += ((s >> np.uint64(i)) & np.uint64(1)).astype(float)
        return 2 * same / (self.len + len(q))

    def keywords(self, q):
        out, size = np.zeros(len(self.names)), 0
        for g, c in collections.Counter(self.grams(q.lower())).items():
            k = np.searchsorted(self.word, hash(g))
            if k == len(self.word) or self.word[k] != hash(g): continue
            a = c * self.idf[k]; size += a * a; s = slice(self.start[k], self.start[k + 1]); out[self.doc[s]] += self.much[s] * a
        return out / (math.sqrt(size) or 1)

    def __call__(self, q, meaning):
        return .4 * meaning + .3 * self.spelling(q) + .3 * self.keywords(q)
