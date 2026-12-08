"""invisibles: characters that show nothing but split the words around them, so that a search misses them: a
soft hyphen (U+00AD, a page's hint where a word may break: "op‹shy›ti‹shy›mal"), a zero-width space (U+200B), a
word joiner (U+2060) and a byte-order mark (U+FEFF) inside the text. They go.

A zero-width joiner (U+200D) goes unless it stands between two emoji, where it joins them into one (a black
cat, a family): one left on its own, or by a word, is what remains of an emoji the page lost. A line that held
only such characters becomes a blank line, and no two blank lines are left together.

The note's heading is left as it is, and so are notes listed in keep-as-is.txt.
"""
import re

from .common import Result
from .furniture import keep_as_is

ALWAYS = re.compile("[\u00ad\u200b\u2060\ufeff]")
EMOJI = "\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u20E3\u2190-\u21FF\u2300-\u23FF"
LONE_JOINER = re.compile(rf"(?<![{EMOJI}])\u200d|\u200d(?![{EMOJI}])")


def clean(text):
    return LONE_JOINER.sub("", ALWAYS.sub("", text))


def changes(note):
    lines = note.body.split("\n")
    out, n = [lines[0]], 0
    for l in lines[1:]:
        new = clean(l)
        if new != l:
            n += len(l) - len(new)
            if not new.strip():
                new = ""
                if out and not out[-1].strip():
                    continue
        out.append(new)
    return out, n


def is_family(note):
    if note.name in keep_as_is() or not (ALWAYS.search(note.body) or "\u200d" in note.body):
        return False
    return changes(note)[1] > 0


def extract(note):
    out, n = changes(note)
    if not n:
        return None, "nothing to change"
    rows = []
    old = [l for l in note.body.split("\n") if clean(l) != l]
    for l in old[:6]:
        shown = l.replace("\u00ad", "‹shy›").replace("\u200b", "‹zwsp›").replace("\u2060", "‹wj›").replace("\ufeff", "‹bom›").replace("\u200d", "‹zwj›")
        i = max(0, min(k for k in (l.find(c) for c in "\u00ad\u200b\u2060\ufeff\u200d") if k >= 0) - 60)
        rows.append(f"row: {shown[i:i + 160]}\x1f{clean(l)[i:i + 140]}")
    return Result(note.name, "invisibles", f"{n} characters", "\n".join(out) + note.text[len(note.body):],
                  notes=[f"{n} invisible characters gone, on {len(old)} lines"] + rows), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: invisible characters", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
