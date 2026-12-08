"""invisibles: characters that show nothing but split the words around them, so that a search misses them: a
soft hyphen (U+00AD, a page's hint where a word may break: "op‹shy›ti‹shy›mal"), a zero-width space (U+200B), a
word joiner (U+2060) and a byte-order mark (U+FEFF) inside the text. They go; a soft hyphen standing alone
between two words, where the page meant a dash ("red ‹shy› blue"), becomes "–".

A zero-width joiner (U+200D) goes unless it stands between two emoji, where it joins them into one (a black
cat, a family): one left on its own, or by a word, is what remains of an emoji the page lost. A line that held
only such characters becomes a blank line, and no two blank lines are left together.

In a clip, a no-break space (U+00A0) between two words becomes a plain space, so that a search for the two
words finds them (round 20; not in code, nor in your own notes, where you may have typed it).

The note's heading is left as it is, and so are notes listed in keep-as-is.txt.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is

ALWAYS = re.compile("[\u00ad\u200b\u2060\ufeff]")
EMOJI = "\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u20E3\u2190-\u21FF\u2300-\u23FF"
LONE_JOINER = re.compile(rf"(?<![{EMOJI}])\u200d|\u200d(?![{EMOJI}])")
NBSP = re.compile(r"(?<=\w)\u00a0(?=\w)")


def clean(text, nbsp=False):
    text = re.sub(r"(?<=\S) \u00ad (?=\S)", " \u2013 ", text)            # a soft hyphen a page used as a dash
    text = LONE_JOINER.sub("", ALWAYS.sub("", text))
    return NBSP.sub(" ", text) if nbsp else text


def changes(note):
    lines = note.body.split("\n")
    clip, code = bool(sitemenus.source(note)), False
    out, n, pairs = [lines[0]], 0, []
    for l in lines[1:]:
        if l.lstrip().startswith("```"):
            code = not code
        new = clean(l, clip and not code and not l.startswith(("    ", "\t")))
        if new != l:
            n += sum(1 for a, b in zip(l, new) if a != b) if len(new) == len(l) else len(l) - len(new)
            pairs.append((l, new))
            if not new.strip():
                new = ""
                if out and not out[-1].strip():
                    continue
        out.append(new)
    return out, n, pairs


def is_family(note):
    if note.name in keep_as_is() or not (ALWAYS.search(note.body) or "\u200d" in note.body or NBSP.search(note.body)):
        return False
    return changes(note)[1] > 0


def extract(note):
    out, n, pairs = changes(note)
    if not n:
        return None, "nothing to change"
    rows = []
    old = [l for l, _ in pairs]
    for l, new in pairs[:6]:
        shown = l.replace("\u00a0", "‹nbsp›").replace("\u00ad", "‹shy›").replace("\u200b", "‹zwsp›").replace("\u2060", "‹wj›").replace("\ufeff", "‹bom›").replace("\u200d", "‹zwj›")
        i = max(0, min(k for k in (l.find(c) for c in "\u00ad\u200b\u2060\ufeff\u200d\u00a0") if k >= 0) - 60)
        rows.append(f"row: {shown[i:i + 160]}\x1f{new[i:i + 140]}")
    return Result(note.name, "invisibles", f"{n} characters", "\n".join(out) + note.text[len(note.body):],
                  notes=[f"{n} invisible characters gone, on {len(old)} lines"] + rows), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: invisible characters", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
