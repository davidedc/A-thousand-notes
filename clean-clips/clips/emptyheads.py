"""emptyheads: headings of a page's furniture with nothing under them, left when the clip lost what they held:

    ## Table of contents                ← goes: nothing under it before the next heading of its rank
    ## Introduction

A heading goes when it is one of these, with nothing under it before the next heading of its rank or higher, or
the end: "See also", "Table of contents", "Contents", "References", "Further reading", "Links", "Resources",
"Related", "Home", "Videos", "Search", "Site search", "Navigation", "Menu", "Categories", "Archives", "Recent
posts", "Meta", "Social", "The latest", "Legal", "Loading comments…", GitHub's "master" and "Launching GitHub
Desktop…", and "Follow <site> online:". Other empty headings stay: a list of chapters or a profile's fields is
built of them. Only clips; notes listed in keep-as-is.txt are left alone.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

FURNITURE = re.compile(r"(?i)^(?:see also|table of contents|contents|references|further reading|links|resources|"
                       r"related(?: posts| articles| content)?|home|videos|search|site search|navigation|menu|categories|"
                       r"archives|recent posts|meta|social|the latest|legal|loading comments(?:\.\.\.|…)?|master|"
                       r"launching github desktop(?:\.\.\.|…)?|follow .{1,30} online:?)$")
HEAD = re.compile(r"^(#{1,6})\s+(\S.*?)\s*#*\s*$")


def words(h):
    return re.sub(r"\s+", " ", re.sub(r"[*_\[\]]|\]\([^)]*\)|\([^)]*\)$", "", h)).strip().rstrip(":").strip() + (":" if h.rstrip().endswith(":") else "")


def changes(note):
    lines = note.body.split("\n")
    code, heads = False, []
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        m = HEAD.match(l)
        if i and not code and m:
            heads.append((i, len(m.group(1)), m.group(2)))
    drop = set()
    for k, (i, rank, text) in enumerate(heads):
        t = words(text)
        if not FURNITURE.match(t) and not FURNITURE.match(t.rstrip(":")):
            continue
        nxt = next(((j, r) for j, r, _ in heads[k + 1:]), (len(lines), 0))
        between = [x for x in lines[i + 1:nxt[0]] if x.strip()]
        if not between and (nxt[1] == 0 or nxt[1] <= rank):
            drop.add(i)
    out = []
    for i, l in enumerate(lines):
        if i in drop:
            continue
        if not l.strip() and out and not out[-1].strip() and (i - 1 in drop or i + 1 in drop):
            continue
        out.append(l)
    return out, [lines[i].strip() for i in sorted(drop)]


def is_family(note):
    if note.name in keep_as_is() or not sitemenus.source(note) or "\n#" not in note.body:
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, gone = changes(note)
    if not gone:
        return None, "nothing to change"
    return Result(note.name, "emptyheads", f"{len(gone)} headings", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {g[:200]}\x1f" for g in gone]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: empty furniture headings", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
