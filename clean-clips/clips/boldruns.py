"""boldruns: bold text that a converter cut into pieces, so that "**Gard****ens**" shows one word in bold but a search
for "Gardens" misses it. Apple Notes and some pages wrote a word's letters in separate bold runs; each "****" is
one run closing and the next opening. The words do not change, only where the bold marks are:

- "****" with a letter or digit on one side and no space on the other joins the two runs: "**Gard****ens**" →
  "**Gardens**", "**Ta****ble lamp**" → "**Table lamp**";
- "****" around a whole item, "1. ****A title****: more" or "****Note****: …", becomes "**";
- a "****" with nothing to make bold, alone at the start or the end of a line ("**** a sketch, by …",
  "… by Jules Doe ****", "> ****"), goes.

A line of only stars or dashes (a rule), "****" between two signs ("|****|" in ASCII art), "****" in the middle
of a sentence, code and inline code are left alone, and so are notes listed in keep-as-is.txt.
"""
import re

from .common import Result
from .furniture import keep_as_is

FOUR = r"(?<!\*)\*\*\*\*(?!\*)"
JOIN = re.compile(rf"(?<=[\w])(?<!\\){FOUR}(?=[^\s*])|(?<=[^\s*\\]){FOUR}(?=\w)")
WRAP = re.compile(rf"^(\s*(?:>\s*)?(?:\d+\.\s+|[-*+]\s+)?){FOUR}(?=\S)([^*\n]*?[^\s*]){FOUR}")
LONE = re.compile(rf"^(\s*(?:>\s*)?){FOUR}(?:\s+|$)|\s+{FOUR}\s*$")
RULE = re.compile(r"\s*(?:[*_\-]\s*){3,}")


def fix(line):
    if RULE.fullmatch(line) or "****" not in line:
        return line
    keep = {}

    def hide(m):
        keep[f"\x00{len(keep)}\x00"] = m.group(0)
        return f"\x00{len(keep) - 1}\x00"
    s = re.sub(r"`[^`\n]*`", hide, line)
    s = WRAP.sub(r"\1**\2**", s)
    if s.count("**") > s.count("****") * 2:              # other bold marks on the line: the pieces are bold runs
        s = JOIN.sub("", s)
    s = LONE.sub(lambda m: m.group(1) if m.group(1) is not None else "", s)
    for k, v in keep.items():
        s = s.replace(k, v)
    return s


def changes(note):
    lines = note.body.split("\n")
    rows, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if not i or code or l.startswith(("    ", "\t")):
            continue
        new = fix(l)
        if new != l:
            rows.append((l, new))
            lines[i] = new
    return lines, rows


def is_family(note):
    if note.name in keep_as_is() or "****" not in note.body:
        return False
    return bool(changes(note)[1])


def extract(note):
    from . import sitemenus
    lines, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    whose = "a clip" if sitemenus.source(note) else "a note of yours"
    return Result(note.name, "boldruns", f"{len(rows)} lines, {whose}", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"row: {b[:200]}\x1f{a[:200]}" for b, a in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: bold text in pieces", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
