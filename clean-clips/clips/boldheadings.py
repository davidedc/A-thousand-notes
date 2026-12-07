"""boldheadings: headings set in bold as well, as a page's styled titles came through: "## **Results**" becomes
"## Results". A heading broken into bold pieces ("### **Wo****rksho****p**", where the page styled letters apart)
is joined up ("### Workshop"). Only a heading that is bold from end to end changes: "## **Note:** more" stays.
Code, and notes listed in keep-as-is.txt, are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

HEADING = re.compile(r"^(#{1,6} )(\*\*|__)(.+)\2(\s*)$")


def unbold(line):
    m = HEADING.match(line)
    if not m:
        return None
    inner = m.group(3).replace(m.group(2) * 2, "")         # "Wo****rksho" → "Worksho": pieces set apart
    if m.group(2) in inner or not inner.strip() or inner != inner.strip() or inner.startswith("#"):
        return None                                          # "**A** and **B**": two bold parts, not one
    return m.group(1) + inner


def changes(note):
    lines = note.body.split("\n")
    out, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if not code and l.startswith("#"):
            new = unbold(l.rstrip())
            if new and new != l:
                out.append((i, new))
    return lines, out


def is_family(note):
    return note.name not in keep_as_is() and bool(re.search(r"(?m)^#{1,6} (?:\*\*|__)", note.body)) and bool(changes(note)[1])


def extract(note):
    lines, out = changes(note)
    if not out:
        return None, "nothing to change"
    notes_ = [f"{lines[i]} → {new}" for i, new in out]
    for i, new in out:
        lines[i] = new
    return Result(note.name, "boldheadings", f"{len(out)} heading{'s' if len(out) != 1 else ''}",
                  "\n".join(lines) + note.text[len(note.body):], notes=notes_[:60]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: bold headings", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
