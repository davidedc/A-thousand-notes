"""footnotes: Wikipedia's footnote links in a clipped article: the numbers in the text that lead to its notes
("[❲1❳](…#cite_note-1)", "[12](…#cite_note-12)", "[❲a❳](…#cite_note-a)"), the arrows in the list of notes that lead
back ("[^](…#cite_ref-1)", "[Jump up ^](…)", "[Jump up to: a](…) [b](…)", "[↑](…)"), and its "[citation needed]"
marks. They go, with the space before a number in the text. The notes themselves stay.

Only links that lead to a "#cite_note" or "#cite_ref" anchor, or to Wikipedia's page on a mark ("Citation
needed", "Verifiability"…), and whose words are a mark (a number, a letter, "^", "↑", "Jump up…", "citation
needed"), are read. Code, and notes listed in keep-as-is.txt, are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

LABEL = (r"(?:❲\s*)?(?:\d{1,3}|[a-z]{1,2}|note \d{1,3}|[a-z]+ \d{1,3}|\^|↑|jump up(?: \^| ↑| to:?(?: ?[a-z]{1,2})?)?|\^ ?[a-z]{1,2}"
         r"|citation needed|clarification needed|dubious(?: – discuss)?|failed verification|better source needed"
         r"|when\?|who\?|according to whom\?|by whom\?|page needed|full citation needed|not in citation given|vague)"
         r"(?:\s*❳)?")
MARK = re.compile(r"\s?(\*{1,2}|_{1,2}|\^)?\[(?i:" + LABEL + r")\]\((?:[^)\s]*#cite_(?:note|ref)[^)\s]*|https?://[\w.]*wikipedia\.org/wiki/"
                  r"(?:Wikipedia|Help):[^)\s]*)\)(?(1)(?:\*{1,2}|_{1,2}|\^)?)")


def changes(note):
    lines = note.body.split("\n")
    out, n, code = [], 0, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if code or i == 0 or "#cite_" not in l and "wiki/Wikipedia:" not in l and "wiki/Help:" not in l:
            out.append(l)
            continue
        new, k = MARK.subn("", l)
        if k:
            new = re.sub(r"^(\s*(?:[*-]|\d{1,3}\.)) {2,}", r"\1 ", new)    # "1.  Smith" after "1. [^](…) Smith"
        n += k
        out.append(new)
    return out, n


def is_family(note):
    if note.name in keep_as_is() or ("#cite_" not in note.body and "wiki/Wikipedia:" not in note.body):
        return False
    return changes(note)[1] > 0


def extract(note):
    out, n = changes(note)
    if not n:
        return None, "nothing to change"
    old = note.body.split("\n")
    rows = [(a.strip(), b.strip()) for a, b in zip(old, out) if a != b]
    return Result(note.name, "footnotes", f"{n} footnote links", "\n".join(out) + note.text[len(note.body):],
                  notes=[f"{a[:160]} → {b[:160]}" for a, b in rows[:12]]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: Wikipedia's footnote links", intro, items,
                      lambda it: [tuple(x.split(" → ", 1)) for x in it["notes"]])
