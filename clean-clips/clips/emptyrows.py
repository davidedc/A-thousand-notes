"""emptyrows: table rows with nothing in them, left by a clipped page's layout tables. In a table (rows over a
"|---|" line) an empty row ("| | |") goes, but the row just over the "|---|" line stays (the table needs its head
row), unless every row of the table is empty: then the whole table goes. Lines starting with "|" without a "|---|" line are not a table (they can
be a drawing in text: "| |" is part of a box), so there only a line of bare pipes ("||||||") goes. Code, and
notes listed in keep-as-is.txt, are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

EMPTY = re.compile(r"^\s*\|[\s|]*\|\s*$")
PIPES = re.compile(r"^\s*\|{3,}\s*$")
RULE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")


def changes(note):
    lines = note.body.split("\n")
    drop, code, i = set(), False, 0
    while i < len(lines):
        l = lines[i]
        if l.lstrip().startswith("```"):
            code = not code
            i += 1
            continue
        if code or not l.lstrip().startswith("|"):
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].lstrip().startswith("|"):
            j += 1
        block = range(i, j)
        rows = [k for k in block if not RULE.match(lines[k])]
        if len(rows) == len(block):                          # no "|---|": not a table
            drop.update(k for k in rows if PIPES.match(lines[k]))
        elif rows and all(EMPTY.match(lines[k]) for k in rows):
            drop.update(block)
        else:
            for k in rows:
                if EMPTY.match(lines[k]) and not (k + 1 < j and RULE.match(lines[k + 1])):
                    drop.add(k)
        i = j
    return lines, sorted(drop)


def is_family(note):
    return note.name not in keep_as_is() and bool(re.search(r"(?m)^\s*\|[\s|]*\|\s*$", note.body)) and bool(changes(note)[1])


def extract(note):
    lines, drop = changes(note)
    if not drop:
        return None, "nothing to change"
    gone = set(drop)
    out = []
    for k, l in enumerate(lines):
        if k in gone:
            continue
        if not l.strip() and out and not out[-1].strip() and k - 1 in gone:
            continue
        out.append(l)
    return Result(note.name, "emptyrows", f"{len(drop)} empty row{'s' if len(drop) != 1 else ''}",
                  "\n".join(out) + note.text[len(note.body):], notes=[f"{lines[k]} → " for k in drop][:40]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: empty table rows", intro, items, lambda it: [(x[:-3], "") for x in it["notes"]])
