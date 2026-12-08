"""sourceurls: in a note made of several pictures clipped from one page, Evernote wrote the page's address over
each picture, and often the page's title too:

    # A page of drawings

    **SourceURL:** <https://example.com/drawings>
    ![](assets/A-page-of-drawings/one.png)

    # A page of drawings                         ← goes: the title again
    **SourceURL:** <https://example.com/drawings>  ← goes: the address again
    ![](assets/A-page-of-drawings/two.png)

A "SourceURL:" line goes when its address is the note's own (its card's, or the address on its last line) or
one a "SourceURL:" line above already gave. One that gives a picture's own address (each picture saved from its
own file) stays: it says where that picture came from. In a note with two or more "SourceURL:" lines, a heading
that says the note's heading again goes too, wherever it is; one that links elsewhere stays.

Notes listed in keep-as-is.txt are left alone.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

SU = re.compile(r"(?i)^\s*\*\*\s*source ?url\s*:?\s*\*\*\s*:?\s*<?(https?://[^\s>]+?)>?\s*$")
HEAD = re.compile(r"^#{1,6}\s+\S")


def norm(s):
    s = re.sub(r"^#{1,6}\s+", "", s.strip())
    s = re.sub(r"(\*\*|__|\*|_)(.+?)\1", r"\2", s)
    return re.sub(r"\W+", " ", s).strip().lower()


def address(u):
    return u.rstrip("/").lower()


def changes(note):
    lines = note.body.split("\n")
    src = sitemenus.source(note)
    seen = {address(src)} if src else set()
    many = sum(1 for l in lines if SU.match(l)) >= 2
    h = norm(note.heading)
    drop, rows, code = set(), [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if code or i == 0:
            continue
        m = SU.match(l)
        if m:
            u = address(m.group(1))
            if u in seen:
                drop.add(i); rows.append((l.strip(), "the address again"))
            seen.add(u)
        elif many and h and HEAD.match(l) and "](" not in l and norm(l) == h:
            drop.add(i); rows.append((l.strip(), "the title again"))
    out = []
    for i, l in enumerate(lines):
        if i in drop:
            continue
        if not l.strip() and out and not out[-1].strip() and (i - 1 in drop or i + 1 in drop):
            continue                                  # no double blank line where a line went
        out.append(l)
    return out, rows


def is_family(note):
    if note.name in keep_as_is() or not re.search(r"(?im)^\s*\*\*\s*source ?url", note.body):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    return Result(note.name, "sourceurls", f"{len(rows)} lines", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {l[:200]}\x1f" for l, _ in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: addresses and titles said again over each picture", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
