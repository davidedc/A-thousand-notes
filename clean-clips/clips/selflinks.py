"""selflinks: a link whose words are its own address, written twice, is written once:

    [https://example.org/a-page](https://example.org/a-page)    →    <https://example.org/a-page>

It links the same page and reads the same. Only clips; code, inline code, a link with a title and notes listed in
keep-as-is.txt are left alone.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

SELF = re.compile(r"(?<![!\]])\[(https?://[^\]\s<>]+)\]\((https?://[^)\s<>]+)\)")


def same(a, b):
    return a == b or a.rstrip("/") == b.rstrip("/")


def fix(line):
    parts = re.split(r"(`[^`\n]*`)", line)                 # inline code stays as it is
    for k in range(0, len(parts), 2):
        parts[k] = SELF.sub(lambda m: f"<{m.group(2)}>" if same(m.group(1), m.group(2)) else m.group(0), parts[k])
    return "".join(parts)


def changes(note):
    lines = note.body.split("\n")
    out, rows, code = [], [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i and not code and not l.startswith(("    ", "\t")) and "](" in l:
            new = fix(l)
            if new != l:
                rows.append((l, new))
                l = new
        out.append(l)
    return out, rows


def is_family(note):
    if note.name in keep_as_is() or not SELF.search(note.body) or not sitemenus.source(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    n = sum(len(SELF.findall(b)) - len(SELF.findall(a)) for b, a in rows)
    return Result(note.name, "selflinks", f"{n} links", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {b[:200]}\x1f{a[:200]}" for b, a in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: links written twice", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
