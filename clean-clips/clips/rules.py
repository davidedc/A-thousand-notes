"""rules: a horizontal rule twice in a row, or a rule that ends a note.

Clipped pages often put two dividers where the page had one, with only blank lines between them ("- - - -",
then "- - - -" again), and many end with a divider right above the note's own dates (a closing row of underscores, which
boxes an email's small print with the row above it, stays). Rules with nothing but
blank lines between them become one, and a rule that is the last thing in a note's text goes. A row of unbroken
dashes right under a line of text is not a rule (it makes that line a heading) and stays; nothing changes inside code. A note holding what is left of a table (rows like "*--", "*----") is
left as it is.
"""
import re

from .common import Result

RULE = re.compile(r"^[ \t]{0,3}(?:-{3,}|\*{3,}|_{3,}|-(?:[ \t]+-){2,}|\*(?:[ \t]+\*){2,}|_(?:[ \t]+_){2,})[ \t]*$")


def is_rule(lines, i, keep):
    """A rule, not the underline that makes the line above a heading: only unbroken dashes right under text
    do that ("- - -", "***" and "___" are rules wherever they are)."""
    l = lines[i]
    if not RULE.match(l):
        return False
    if not re.fullmatch(r"[ \t]*-+[ \t]*", l) or i == 0:
        return True
    above = lines[i - 1]
    return not above.strip() or not keep[i - 1] or bool(RULE.match(above))


def changes(body):
    """(new body, how many doubled rules went, whether a closing rule went)."""
    lines = body.split("\n")
    keep = [True] * len(lines)
    code, last_rule, doubled = False, None, 0
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code, last_rule = not code, None
            continue
        if code:
            continue
        if is_rule(lines, i, keep):
            if last_rule is not None:
                keep[i] = False
                doubled += 1
                for j in range(last_rule + 1, i):       # and the blank lines between them
                    keep[j] = False
            else:
                last_rule = i
        elif l.strip():
            last_rule = None
    closing = False
    rest = [i for i in range(len(lines)) if keep[i] and lines[i].strip()]
    if rest and not code and rest[-1] > 0 and is_rule(lines, rest[-1], keep) and "_" not in lines[rest[-1]]:
        keep[rest[-1]] = False
        closing = True
    new = "\n".join(l for l, k in zip(lines, keep) if k)
    if closing:
        new = new.rstrip("\n") + "\n" * (len(body) - len(body.rstrip("\n")))
    return new, doubled, closing


TABLE_LEFTOVER = re.compile(r"^\*-{2,}[ \t]*$", re.M)


def is_family(note):
    body = note.body
    if TABLE_LEFTOVER.search(body):                  # what is left of a table: its rows of marks stay as they are
        return False
    return ("---" in body or "- -" in body or "***" in body or "* *" in body or "___" in body) and changes(body)[0] != body


def extract(note):
    new, doubled, closing = changes(note.body)
    if new == note.body:
        return None, "nothing to fix"
    what = ", ".join(x for x in (f"{doubled} doubled rule{'s' * (doubled != 1)} made one" if doubled else "",
                                 "the closing rule dropped" if closing else "") if x)
    return Result(note.name, "rules", what, new + note.text[len(note.body):], notes=[what]), None
