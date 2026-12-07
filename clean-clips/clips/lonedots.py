"""lonedots: lines that are only a full stop, left in a clip where a page had a vote counter, a separator dot or
an empty caption: "." on a line of its own, after a blank line (or after another such line). They go.

A "." straight under a line, with no blank line between, stays: there it ends a sentence, as under a formula a
page showed as a picture. Only clips (notes with a source address) are read; code and indented lines are left
alone, and so are notes listed in keep-as-is.txt.
"""
import re

from . import sitemenus
from .common import Result
from .furniture import keep_as_is


def changes(note):
    """(new lines, [the line above each dot that went])."""
    lines = note.body.split("\n")
    out, above, code, after_dot = [], [], False, False
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
        if i and not code and not l.startswith(("    ", "\t")) and l.strip() == "." \
                and (after_dot or not lines[i - 1].strip()):
            above.append(next((x.strip() for x in reversed(out) if x.strip()), ""))
            after_dot = True
            continue
        if after_dot and not l.strip() and out and not out[-1].strip():
            continue                                  # no double blank line where a dot went
        if l.strip():
            after_dot = False
        out.append(l)
    return out, above


def is_family(note):
    if note.name in keep_as_is() or "\n." not in note.body or not sitemenus.source(note):
        return False
    return bool(changes(note)[1])


def extract(note):
    out, above = changes(note)
    if not above:
        return None, "nothing to change"
    return Result(note.name, "lonedots", f"{len(above)} lines", "\n".join(out) + note.text[len(note.body):],
                  notes=[f"{len(above)} lines that were only a full stop gone"]
                  + [f"row: {a[:100]}\n.\x1f{a[:100]}" for a in above[:6]]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: lone full stops", intro, items,
                      lambda it: [tuple(x[5:].split("\x1f", 1)) for x in it["notes"] if x.startswith("row: ")])
