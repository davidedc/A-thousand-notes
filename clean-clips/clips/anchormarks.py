"""anchormarks: the marks a page puts after a heading or a comment's date to link to that very spot ("¶", "#",
"§", "🔗", "⚓", "Permalink", or nothing at all): "## Setting up [¶](https://example.org/docs#setting-up)",
"March 3, 2011 at 9:12 pm [#](https://example.org/post#comment-12)". The mark goes; the heading or the date
stays. Only a link whose address has a "#" part, and whose words are such a mark, is read. Code, and notes
listed in keep-as-is.txt, are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

MARK = re.compile(r"(?<![!\]])\s?\[\s*(?:¶|#|§|🔗|⚓|∞|(?i:permalink)|)\s*\]\([^)\s]*#[^)\s]*\)")


def changes(note):
    lines = note.body.split("\n")
    out, n, code = [], 0, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if code or i == 0 or "#" not in l or "](" not in l:
            out.append(l)
            continue
        new, k = MARK.subn("", l)
        if k and not new.strip(" #*-|"):
            new = ""                                    # nothing but the mark: the line goes
        n += k
        out.append(new.rstrip() if k else l)
    return out, n


def is_family(note):
    if note.name in keep_as_is():
        return False
    return changes(note)[1] > 0


def extract(note):
    out, n = changes(note)
    if not n:
        return None, "nothing to change"
    old = note.body.split("\n")
    rows = [(a.strip(), b.strip()) for a, b in zip(old, out) if a != b]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out))
    return Result(note.name, "anchormarks", f"{n} marks", text + note.text[len(note.body):],
                  notes=[f"{a[:160]} → {b[:160]}" for a, b in rows[:12]]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: marks that link a heading to itself", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
