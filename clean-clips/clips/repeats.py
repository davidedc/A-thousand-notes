"""repeats: a line of a clipped page said twice in a row, as a page shows a title over a link to the same title,
or a caption twice: the second goes. Only whole lines of three words or more, or links, are read, in a web clip
(a note that ends with its source address or holds a card). These stay:

- code, and anything that looks like code (";", "{", "}", "=", "()", "<<", "::", "->", a call such as "f(x)",
  a quoted string and a comma, brackets that are not a link, backquotes);
- a quoted line ("> …"), a list item, a table row, a heading, a picture, a rule;
- a line under 12 characters.

Notes listed in keep-as-is.txt are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

CODEISH = re.compile(r"[;{}=`]|\(\)|<<|>>|::|->|\+=|\w\(|[\"'],|^\s*(?:end|return|else|fi|done|def|function)\b")
SKIP = re.compile(r"^(?:>|[*-] |\d{1,3}[.)] |\||#|!\[|\[!\[|- - -|\* \* \*|[-*_]{3,}$)")
WEB_END = re.compile(r"^https?://\S+$")
CARD = re.compile(r"^\*\*\[.*\]\(https?://[^)]+\)\*\* · ")


def web_clip(lines):
    nb = [l.strip() for l in lines if l.strip()]
    return bool(nb) and (WEB_END.match(nb[-1]) or any(CARD.match(x) for x in nb[:6]))


def changes(note):
    lines = note.body.split("\n")
    if not web_clip(lines):
        return lines, []
    gone, code, prev = [], False, None
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            prev = None
            continue
        s = l.strip()
        if code or i == 0 or l.startswith(("    ", "\t")):
            prev = None if s else prev
            continue
        if not s:
            continue
        if (prev is not None and s == lines[prev].strip() and len(s) >= 12 and not SKIP.match(s) and not CODEISH.search(s)
                and not ("[" in s and "](" not in s) and (len(s.split()) >= 3 or "](http" in s)):
            gone.append(i)
            continue
        prev = i
    return lines, gone


def is_family(note):
    if note.name in keep_as_is():
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, gone = changes(note)
    if not gone:
        return None, "nothing to change"
    out = []
    for k, l in enumerate(lines):
        if k in gone:
            continue
        if not l.strip() and out and not out[-1].strip() and k - 1 in gone:
            continue
        out.append(l)
    return Result(note.name, "repeats", f"{len(gone)} line{'s' if len(gone) > 1 else ''} said twice",
                  "\n".join(out) + note.text[len(note.body):], notes=[lines[k].strip()[:120] for k in gone][:20]), None


def review_page(items, intro):
    from .review import lines_page
    return lines_page("Clean clips: a line said twice in a row", intro, items,
                      lambda it: [(x, "") for x in it["notes"]])
