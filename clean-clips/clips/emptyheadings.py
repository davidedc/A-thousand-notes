"""emptyheadings: headings with nothing in them, left where a page set a picture or a blank as a heading: "## ",
"# ", "## * *", "## ." (the hashes, a space, then nothing but spaces, "*", "_" or a full stop). They go. A lone
"#" with nothing after it stays: in a clip of a shell or CoffeeScript page it is a comment line of the code.
Code, and notes listed in keep-as-is.txt, are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

EMPTY = re.compile(r"^#{1,6} [\s*_.]*$")


def changes(note):
    lines = note.body.split("\n")
    gone, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if not code and i and EMPTY.match(l):
            gone.append(i)
    return lines, gone


def is_family(note):
    if note.name in keep_as_is() or not re.search(r"(?m)^#{1,6} [\s*_.]*$", note.body):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, gone = changes(note)
    if not gone:
        return None, "nothing to change"
    out = []
    for k, l in enumerate(lines):
        if k in gone:
            continue
        if not l.strip() and out and not out[-1].strip() and k - 1 in gone:
            continue
        out.append(l)
    return Result(note.name, "emptyheadings", f"{len(gone)} empty heading{'s' if len(gone) > 1 else ''}",
                  "\n".join(out) + note.text[len(note.body):], notes=[repr(lines[k]) for k in gone][:10]), None
