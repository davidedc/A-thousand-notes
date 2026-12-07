"""twice: a page saved two or three times into one note. Two shapes:

- the note's text is copies of one page, each starting with the same line ("[Log in / Register](…)" in a clip
  of Reddit's old mobile site, which also ends each copy with its app prompt: "50% Faster", "Infinite Scroll",
  "Autoplay GIFs", "Continue", "or go to the mobile site"). When every line of the other copies is in the
  longest one, and they make at least 8 lines and three in ten of the note's, the longest copy stays and the
  others go, with the app prompt;
- a run of lines comes again later, word for word: at least 8 lines and 600 characters, and at least three in
  ten of the note's lines. The second run goes.

The clip's source address on the last line stays. Code inside a copy is compared like the rest. Notes listed in
keep-as-is.txt are left alone.
"""
import re

from .common import PICTURE, Result, picture_path
from .furniture import keep_as_is

PROMPT = re.compile(r"^(?:50% Faster|Infinite Scroll|Autoplay GIFs|Continue|or go to the \[mobile site\]\([^)]*\))$")
SOURCE = re.compile(r"^https?://\S+$")


def parts(note):
    lines = note.body.split("\n")
    nb = [k for k in range(1, len(lines)) if lines[k].strip()]
    if nb and SOURCE.match(lines[nb[-1]].strip()):
        nb = nb[:-1]
    return lines, nb


def copies(lines, nb):
    """[[line indices]] of copies that start with the same first line, or None."""
    if len(nb) < 12:
        return None
    first = lines[nb[0]].strip()
    if len(first) < 12:
        return None
    starts = [p for p, k in enumerate(nb) if lines[k].strip() == first]
    if len(starts) < 2:
        return None
    return [nb[a:b] for a, b in zip(starts, starts[1:] + [len(nb)])]


def changes(note):
    """(lines, indices that go, what was found)"""
    lines, nb = parts(note)
    cs = copies(lines, nb)
    if cs:
        text = lambda c: [lines[k].strip() for k in c if not PROMPT.match(lines[k].strip())]
        longest = max(cs, key=lambda c: len(text(c)))
        have = set(text(longest))
        dropped = sum(len(text(c)) for c in cs if c is not longest)
        if all(set(text(c)) <= have for c in cs) and dropped >= 8 and 10 * dropped >= 3 * len(nb):
            gone = {k for c in cs if c is not longest for k in c}
            gone |= {k for k in longest if PROMPT.match(lines[k].strip())}
            return lines, gone, f"{len(cs)} copies, the longest kept"
    s = [lines[k].strip() for k in nb]
    n = len(s)
    at = {}
    for p, x in enumerate(s):
        at.setdefault(x, []).append(p)
    best = (0, 0, 0)
    for i in range(n):
        if len(s[i]) < 25:
            continue
        for j in at[s[i]]:
            if j <= i:
                continue
            L = 0
            while j + L < n and i + L < j and s[i + L] == s[j + L]:
                L += 1
            if L > best[0]:
                best = (L, i, j)
    L, i, j = best
    if L >= 8 and sum(len(x) for x in s[j:j + L]) >= 600 and 10 * L >= 3 * n:
        gone = {nb[p] for p in range(j, j + L)}
        first, last = nb[j], nb[j + L - 1]
        gone |= {k for k in range(first, last + 1) if not lines[k].strip()}
        return lines, gone, f"{L} lines said again"
    return lines, set(), ""


def is_family(note):
    if note.name in keep_as_is():
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, gone, what = changes(note)
    if not gone:
        return None, "nothing to change"
    out, last = [], -1
    for k, l in enumerate(lines):
        if k in gone:
            continue
        if not l.strip() and out and not out[-1].strip() and last != k - 1:
            continue                                   # a blank line left over where lines went
        out.append(l)
        last = k
    kept = "\n".join(out)
    pics = [picture_path(r) for k in sorted(gone) for r in PICTURE.findall(lines[k])]
    n = sum(1 for k in gone if lines[k].strip())
    return Result(note.name, "twice", f"{what}: {n} lines go", kept + note.text[len(note.body):],
                  dropped_pictures=[p for p in pics if p and p not in kept],
                  notes=[f"{what}; {n} lines go, from: {lines[min(gone)].strip()[:80]}"]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: a page saved twice in one note", intro, items,
                      lambda it: [(x, "") for x in it["notes"]])
