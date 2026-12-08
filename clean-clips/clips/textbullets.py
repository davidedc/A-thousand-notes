"""textbullets: lines a page bulleted with a character ("• Waterproof", "▪ Two-year warranty") instead of a list, which
show as plain lines, become Markdown list items ("* Waterproof"), so they show as a list:

    • Waterproof to 30 m                   →      * Waterproof to 30 m
    • Two-year warranty                           * Two-year warranty

The words stay as they are; a quote keeps its ">". Only clips: your own notes keep the bullets you typed. Code,
indented lines and notes listed in keep-as-is.txt are left alone.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

BULLET = re.compile(r"^((?:>\s*)*)[•▪◦●]\s+(?=\S)")


def changes(note):
    lines = note.body.split("\n")
    out, rows, code = [], [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i and not code and not l.startswith(("    ", "\t")) and BULLET.match(l.lstrip(" ")):
            new = l[:len(l) - len(l.lstrip(" "))] + BULLET.sub(r"\1* ", l.lstrip(" "), count=1)
            rows.append((l, new))
            l = new
        out.append(l)
    return out, rows


def is_family(note):
    if note.name in keep_as_is() or not re.search(r"(?m)^[ >]*[•▪◦●]\s", note.body) or not sitemenus.source(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    return Result(note.name, "textbullets", f"{len(rows)} lines", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {b[:200]}\x1f{a[:200]}" for b, a in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: text bullets", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
