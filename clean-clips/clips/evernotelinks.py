"""evernotelinks: links Evernote made between notes, "[Some note](evernote:///view/123/s1/…/…/)", which go
nowhere now that the notes live in the vault, point at the vault's note of that title:

    see [Notes on the layout engine](evernote:///view/123/s1/ab12…/ab12…/)
    see [Notes on the layout engine](Notes-on-the-layout-engine.md)

A link changes when exactly one other note has a heading of the link's words (case, punctuation and emphasis
aside). The words stay as they are. A link whose words name no note, or several, stays as it was. Any note is
read, yours too: only the link's address changes. Notes listed in keep-as-is.txt are left alone.
"""
import os
import re

from .common import VAULT, Result
from .furniture import keep_as_is

LINK = re.compile(r"\[((?:[^\[\]\n]|\\.)+)\]\(<?(evernote:///view/[^)>\s]+)>?\)")
_heads = None


def key(s):
    s = re.sub(r"(\*\*|__|\*|_)(.+?)\1", r"\2", s.replace("\\", ""))
    return re.sub(r"\W+", " ", s).strip().lower()


def heads():
    """{heading's words: [note names]} for every note in the vault."""
    global _heads
    if _heads is None:
        _heads = {}
        for f in os.listdir(VAULT):
            if f.endswith(".md"):
                with open(VAULT / f, encoding="utf-8") as fh:
                    first = fh.readline().rstrip("\n")
                if first.startswith("# ") and key(first[2:]):
                    _heads.setdefault(key(first[2:]), []).append(f[:-3])
    return _heads


def changes(note):
    rows, kept = [], []

    def sub(m):
        names = [n for n in heads().get(key(m.group(1)), []) if n != note.name]
        if len(names) != 1:
            kept.append(m.group(1))
            return m.group(0)
        rows.append((m.group(1), names[0]))
        return f"[{m.group(1)}]({names[0]}.md)"
    body = LINK.sub(sub, note.body)
    return body, rows, kept


def is_family(note):
    if note.name in keep_as_is() or "evernote:///" not in note.body:
        return False
    return bool(changes(note)[1])


def extract(note):
    body, rows, kept = changes(note)
    if not rows:
        return None, "nothing to change"
    return Result(note.name, "evernotelinks", f"{len(rows)} links", body + note.text[len(note.body):],
                  notes=[f"row: [{w[:120]}](evernote:…)\x1f[{w[:120]}]({n}.md)" for w, n in rows] +
                        [f"row: [{w[:120]}](evernote:…) (no single note of that title: stays)\x1f[{w[:120]}](evernote:…)"
                         for w in kept]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: Evernote links between notes", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
