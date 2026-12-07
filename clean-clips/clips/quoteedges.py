"""quoteedges: a quote that opens or closes with an empty ">" line, as Evernote and some pages wrote them:

    >
    > Words worth keeping.
    >

loses those empty lines; an empty ">" between two paragraphs of a quote stays, as it is what keeps them apart.
A quote holding nothing but empty lines becomes a blank line (it kept a list and the paragraph after it apart).
Code stays.
"""
import re

from .common import Result
from .furniture import keep_as_is

EMPTY = re.compile(r"^\s*>[\s>]*$")
QUOTE = re.compile(r"^\s*>")


def changes(note):
    lines = note.body.split("\n")
    drop, blank, code, i = set(), set(), False, 1
    where = []
    fence = [False] * len(lines)
    for k, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            fence[k] = True
        elif code:
            fence[k] = True
    while i < len(lines):
        if fence[i] or not QUOTE.match(lines[i]):
            i += 1
            continue
        j = i
        while j < len(lines) and not fence[j] and QUOTE.match(lines[j]):
            j += 1
        block = list(range(i, j))                    # one quote: lines i … j-1
        a, b = 0, len(block)
        while a < b and EMPTY.match(lines[block[a]]):
            a += 1
        while b > a and EMPTY.match(lines[block[b - 1]]):
            b -= 1
        drop |= set(block[:a]) | set(block[b:])
        said = lambda k: re.sub(r"\s+", " ", lines[k].strip())[:70]
        if a == b:
            where.append(f"a quote with nothing in it ({len(block)} lines), after “{said(i - 1) if i > 1 else ''}”")
        else:
            if a:
                where.append(f"{a} at the start of the quote “{said(block[a])}”")
            if b < len(block):
                where.append(f"{len(block) - b} at the end of the quote “{said(block[b - 1])}”")
        if a == b:
            blank.add(block[0])                      # an empty quote still kept what was around it apart
        elif b < len(block) and j < len(lines) and lines[j].strip():
            blank.add(block[b])                      # a line right after the quote would otherwise join it
        i = j
    if not drop:
        return lines, 0, []
    out = []
    for k, l in enumerate(lines):
        if k in drop and k not in blank:
            continue
        if (k in blank or not l.strip()) and out and not out[-1].strip() and (k in blank or k - 1 in drop):
            continue                                 # one blank line where the empty quote was
        out.append("" if k in blank else l)
    return out, len(drop), where


def is_family(note):
    return note.name not in keep_as_is() and ">" in note.body and changes(note)[1] > 0


def extract(note):
    lines, n, where = changes(note)
    if not n:
        return None, "nothing to change"
    return Result(note.name, "quoteedges", f"{n} empty quote lines", "\n".join(lines) + note.text[len(note.body):],
                  notes=where[:6] + ([f"and {len(where) - 6} more"] if len(where) > 6 else [])), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: empty lines at a quote's edges", intro, items,
                      lambda it: [(x, "") for x in it["notes"]])
