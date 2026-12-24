"""Keyword search, written out in full: BM25 over several fields, held in three flat arrays."""
import numpy as np

from .words import terms

FIELDS = {'name': 3.0, 'kind': 2.0, 'color': 1.5, 'brand': 1.0, 'extra': .5}


class Keywords:
    def __init__(self, vocab, start, doc, weight, n):
        self.vocab, self.start, self.doc, self.weight, self.n = vocab, start, doc, weight, n

    @classmethod
    def build(cls, products, k=1.2, b=.35):
        """products: a list of {field: text}. How often a word appears counts less and less, long texts are marked down."""
        tf, long = {}, {f: np.array([max(1, len(terms(p[f]))) for p in products], float) for f in FIELDS}
        for f, boost in FIELDS.items():
            mean = long[f].mean()
            for i, p in enumerate(products):
                size = 1 - b + b * long[f][i] / mean
                for t in terms(p[f]):
                    row = tf.setdefault(t, {}); row[i] = row.get(i, 0) + boost / size
        n, vocab, start, doc, weight = len(products), {}, [0], [], []
        for t in sorted(tf):
            vocab[t] = len(vocab); idf = np.log(1 + (n - len(tf[t]) + .5) / (len(tf[t]) + .5))
            for i, v in tf[t].items(): doc.append(i); weight.append(idf * v * (k + 1) / (v + k))
            start.append(len(doc))
        return cls(vocab, np.array(start, np.int32), np.array(doc, np.uint16), np.array(weight, np.float16), n)

    def rows(self, t):
        i = self.vocab.get(t)
        return slice(0, 0) if i is None else slice(self.start[i], self.start[i + 1])

    def __call__(self, words):
        """0 to 1 for every product: the share of the best possible score for these words."""
        out, best = np.zeros(self.n, np.float32), 0.
        for t in dict.fromkeys(words):
            r = self.rows(t); w = self.weight[r].astype(np.float32)
            out[self.doc[r]] += w; best += float(w.max()) if len(w) else 8.
        return out / best if best else out

    def has(self, t):
        out = np.zeros(self.n, bool); out[self.doc[self.rows(t)]] = True
        return out
