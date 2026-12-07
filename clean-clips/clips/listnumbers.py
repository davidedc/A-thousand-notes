"""listnumbers: list numbers a clip split from their items, and lone share-button marks.

- A list number on a line of its own ("2.") followed, past blank lines, by the item's text ("A first title")
  becomes one line again: "2. A first title". A number followed by a picture, a heading, another list item, a
  lone address or link, or nothing was left by the page's layout: it goes, and so does a "0." (a counter's, not a
  list's).
- A "+" alone between blank lines (the icon of a share button) goes. A "+" between the lines of a formula, with
  no blank line around it, stays.

Only clips (notes with a source address) are read. The heading, code and indented lines are left alone, and so
are notes listed in keep-as-is.txt.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

NUMBER = re.compile(r"\s*(\d{1,3})\.\s*")
MARK = re.compile(r"\s*(?:\d{1,3}\.|[*+-])\s*")
ONLY_LINK = re.compile(r"<?https?://\S+>?|\[[^\]]*\]\([^)]*\)")


def changes(note):
    lines = note.body.split("\n")
    out, rows, code, skip = [], [], False, set()
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i in skip:
            continue
        if i == 0 or code or l.startswith(("    ", "\t")):
            out.append(l)
            continue
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        nxt = lines[j] if j < len(lines) else ""
        m = NUMBER.fullmatch(l)
        if m:
            if m.group(1) != "0" and nxt.strip() and not nxt.startswith(("#", "    ", "\t", "```")) \
                    and not MARK.fullmatch(nxt) and not re.match(r"\s*(?:\d+\.|[*+-])\s|\s*\[?!\[", nxt) \
                    and nxt.strip() != "___" and not ONLY_LINK.fullmatch(nxt.strip()):
                out.append(f"{m.group(1)}. {nxt.strip()}")
                rows.append((l.strip() + " / " + nxt.strip(), out[-1]))
                skip |= set(range(i + 1, j + 1))
            else:
                rows.append((l.strip(), ""))
                if out and not out[-1].strip() and not nxt.strip():
                    skip |= set(range(i + 1, j))
            continue
        if l.strip() == "+" and i + 1 < len(lines) and not lines[i - 1].strip() and not lines[i + 1].strip():
            rows.append(("+", ""))
            skip.add(i + 1)
            continue
        out.append(l)
    return out, rows


def is_family(note):
    if note.name in keep_as_is() or not sitemenus.source(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    out, rows = changes(note)
    if not rows:
        return None, "nothing to change"
    joined = sum(1 for _, a in rows if a)
    return Result(note.name, "listnumbers", f"{joined} numbers joined, {len(rows) - joined} lines gone",
                  "\n".join(out) + note.text[len(note.body):],
                  notes=[f"row: {b}\x1f{a}" for b, a in rows]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: list numbers", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
