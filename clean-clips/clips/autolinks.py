"""autolinks: a link whose words are its own address, "[https://example.com/a](https://example.com/a)", shows the
address twice in FSNotes' editor; it becomes "<https://example.com/a>", shown once and still a link (FSNotes, like
every Markdown reader, makes an address in angle brackets a link).

Only a link whose words are the very address it leads to (give or take a last "/", or a "\\_" written for "_");
not a card's ("**[address](address)** · site", which other rules read), a picture's, or one in the heading, in
code, or in a table cell. An address holding a space, a quote mark, a "*", "|" or angle bracket stays as it is:
FSNotes would cut its link short there.
"""
import re

from .common import Result
from .furniture import keep_as_is

LINK = re.compile(r"(?<![!\]\\])\[(https?://[^\]\s]+)\]\((https?://[^)\s]+)\)")
CARD = re.compile(r"^\s*(?:\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)\s*)?\*\*\[")
UNSAFE = re.compile(r"[\s<>'\"*|`　-〿＀-￯]")
LIST_ITEM = re.compile(r"^\s*(?:[*+-]|\d+[.)]|>)\s")


def same(label, url):
    label = re.sub(r"\\(.)", r"\1", label)
    return label.rstrip("/") == url.rstrip("/")


def fix_line(line):
    spans = [m.span() for m in re.finditer(r"`[^`\n]*`", line)]
    done = []

    def sub(m):
        if any(a <= m.start() < b for a, b in spans) or not same(m.group(1), m.group(2)) or UNSAFE.search(m.group(2)):
            return m.group(0)
        done.append(m.group(2))
        return f"<{m.group(2)}>"

    return LINK.sub(sub, line), done


def changes(note):
    lines = note.body.split("\n")
    done, code = [], False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if i == 0 or code or "](http" not in l or CARD.match(l) or l.lstrip().startswith("|"):
            continue
        if l.startswith(("    ", "\t")) and not LIST_ITEM.match(l):
            continue                                 # an indented code line, not a list's
        new, d = fix_line(l)
        if d:
            lines[i] = new
            done += d
    return lines, done


def is_family(note):
    return note.name not in keep_as_is() and "](http" in note.body and bool(changes(note)[1])


def extract(note):
    lines, done = changes(note)
    if not done:
        return None, "nothing to change"
    return Result(note.name, "autolinks", f"{len(done)} addresses", "\n".join(lines) + note.text[len(note.body):],
                  notes=[f"[{u[:80]}]({u[:30]}…) → <{u[:100]}>" for u in done[:8]]
                  + ([f"and {len(done) - 8} more"] if len(done) > 8 else [])), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: addresses shown once", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) if " → " in x else (x, "") for x in it["notes"]])
