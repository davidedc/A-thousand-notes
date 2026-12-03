"""Text similarity between notes, for derived tags and duplicate hints. Plain TF-IDF over words and
link domains, cosine similarity through an inverted index. No model, no network, deterministic."""
import math
import re
from collections import Counter, defaultdict

WORD = re.compile(r"[a-zà-ÿ][a-zà-ÿ0-9]{2,}")
STOP = set("""the and for with that this from you your are was were but not have has had can will
just into out about what when which who how all any its it's our their there them they then than
also more most some such only very via one two new use using used get got like make made via www
http https com org net html htm amp nbsp jpg jpeg png gif image images note notes imported apple
search google youtube twitter github video watch".split()""".split())
MAX_TERMS = 60        # keep each note's strongest terms only: smaller index, less noise
MAX_DF_SHARE = 0.05   # ignore terms in more than 5% of the corpus


def terms(title, text, domains=()):
    words = WORD.findall((title + " " + title + " " + text).lower())
    c = Counter(w for w in words if w not in STOP)
    for d in domains:
        c["@" + d] += 2
    return c


class Index:
    def __init__(self, docs):
        """docs: list of Counter (term -> count)."""
        n = len(docs)
        df = Counter()
        for d in docs:
            df.update(d.keys())
        limit = max(5, int(n * MAX_DF_SHARE))
        self.idf = {t: math.log((n + 1) / (k + 1)) + 1 for t, k in df.items() if 2 <= k <= limit}
        self.vecs = [self.vector(d) for d in docs]
        self.post = defaultdict(list)
        for i, v in enumerate(self.vecs):
            for t, w in v.items():
                self.post[t].append((i, w))

    def vector(self, counts):
        v = {t: (1 + math.log(c)) * self.idf[t] for t, c in counts.items() if t in self.idf}
        top = sorted(v.items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_TERMS]
        norm = math.sqrt(sum(w * w for _, w in top)) or 1.0
        return {t: w / norm for t, w in top}

    def nearest(self, counts, k, exclude=None):
        q = self.vector(counts)
        scores = defaultdict(float)
        for t, w in q.items():
            for i, dw in self.post.get(t, ()):
                scores[i] += w * dw
        if exclude is not None:
            scores.pop(exclude, None)
        return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:k]
