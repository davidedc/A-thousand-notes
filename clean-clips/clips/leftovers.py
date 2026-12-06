"""leftovers: small remains of a page, outside code, in any note:

- an empty list item, a line that is only "*" or "-" (its link or picture was dropped, here or by the page's
  own clipper); a "-" right under a line of text stays, as it may underline a heading;
- "[]" at the end of a heading, what is left of a wiki's "[edit]" link ("## See also[]");
- what Google Reader added to an item it e-mailed: "Sent to you by <name> via Google Reader:", and
  "Things you can do from here:" with its two links to Google Reader;
- a "Read more", "Continue reading", "Read the full story" line whose link the note already has elsewhere (its
  card, its source address), or with no link left at all ("Read more…"). One that is the note's only link to
  the rest of the article stays, and so does a sentence ("Read more about the method here: …").

Notes listed in keep-as-is.txt are left alone.
"""
import re

from .common import Result
from .furniture import keep_as_is

EMPTY_ITEM = re.compile(r"^\s*[*-]\s*$")
EDIT_BRACKETS = re.compile(r"^(#{1,6} .*?\S)\s*\[\]\s*$")
READER_SENT = re.compile(r"^(?:#{1,6} )?(?:\*\*)?Sent to you by .{1,60} via Google Reader:?(?:\*\*)?\s*$", re.I)
READER_THINGS = re.compile(r"^(?:#{1,6} )?(?:\*\*)?Things you can do from here:?(?:\*\*)?\s*$", re.I)
READER_LINK = re.compile(r"^\s*[*-] .*\]\(https?://www\.google\.com/reader/")
READ_MORE = re.compile(r"^\s*(?:[*-] )?\[?(?:read more|continue reading|read the full (?:story|article|post)|read the rest"
                       r"|view (?:the )?(?:full|original) (?:post|article)|read the original)(?: of this (?:story|post|article))?\b", re.I)
LINK = re.compile(r"\[(?:[^\[\]]|\[[^\]]*\])*\]\(([^)\s]+)\)")
URL = re.compile(r"https?://[^\s)\]>]+")


def norm(u):
    return re.sub(r"^https?://(?:www\.)?|[#?].*$|/+$", "", u).lower()


def read_more(lines, i):
    """True when line i is a 'Read more' line that can go."""
    l = lines[i].strip()
    if not READ_MORE.match(l) or l.rstrip("*_ ").endswith(":"):
        return False                                # "Read more about:" introduces a list
    words = re.sub(r"\]\([^)]*\)", "]", l)
    words = re.sub(r"[\[\]*_]", "", words).strip(" .…→»>|-")
    if len(words) > 60 or re.search(r"\b(?:about|at|on|in|here|from)\b.{3,}", words, re.I) and not LINK.search(l):
        return False                                # a sentence, or "Read more at <address>"
    urls = [u for u in LINK.findall(l) if u.startswith("http")] + URL.findall(LINK.sub("", l))
    if not urls:
        return not re.search(r"https?://", l) and len(words) <= 30
    others = {norm(u) for j, x in enumerate(lines) if j != i for u in URL.findall(x)}
    return all(norm(u) in others for u in urls)


def changes(note):
    lines = note.body.split("\n")
    marks, code, new = {}, False, {}
    things = None
    for i, l in enumerate(lines):
        if l.lstrip().startswith("```"):
            code = not code
            continue
        if code or i == 0 or l.startswith("    "):
            continue
        s = l.strip()
        prev = next((lines[j] for j in range(i - 1, 0, -1) if lines[j].strip()), "")
        if EMPTY_ITEM.match(l):
            if s == "-" and lines[i - 1].strip() and not lines[i - 1].lstrip().startswith(("* ", "- ", "#")):
                continue                            # may underline the line above as a heading
            marks[i] = "empty list item"
        elif EDIT_BRACKETS.match(l):
            new[i] = EDIT_BRACKETS.match(l).group(1)
            marks[i] = "wiki [edit] leftover"
        elif READER_SENT.match(s):
            marks[i] = "Google Reader"
        elif READER_THINGS.match(s):
            marks[i] = "Google Reader"
            things = i
        elif things is not None and READER_LINK.match(l) and i - things <= 4:
            marks[i] = "Google Reader"
        elif read_more(lines, i):
            marks[i] = "read more"
    return lines, marks, new


def is_family(note):
    if note.name in keep_as_is():
        return False
    b = note.body
    if not re.search(r"(?m)^\s*[*-]\s*$|\[\]\s*$|Google Reader|Things you can do|(?i:read more|continue reading|read the|view (?:the )?(?:full|original))", b):
        return False
    return bool(changes(note)[1])


def extract(note):
    lines, marks, new = changes(note)
    if not marks:
        return None, "nothing to change"
    out, removed = [], False
    for i, l in enumerate(lines):
        if i in new:
            out.append(new[i])
            removed = False
            continue
        if i in marks:
            removed = True
            continue
        if not l.strip() and removed and out and not out[-1].strip():
            continue
        if l.strip():
            removed = False
        out.append(l)
    body = "\n".join(out)
    kinds = sorted(set(marks.values()))
    note_lines = [f"{marks[i]}: {lines[i].strip()[:100]}" + (f" → {new[i].strip()[:100]}" if i in new else "")
                  for i in sorted(marks) if marks[i] != "empty list item"][:30]
    k = sum(1 for v in marks.values() if v == "empty list item")
    if k:
        note_lines.insert(0, f"{k} empty list items")
    return Result(note.name, "leftovers", "+".join(kinds), body + note.text[len(note.body):], notes=note_lines), None



def review_page(items, intro):
    from .review import lines_page

    def rows(it):
        out = []
        for x in it["notes"]:
            kind, _, line = x.partition(": ")
            before, _, after = line.partition(" → ")
            out.append((f"{kind}: {before}" if line else kind, after))
        return out
    return lines_page("Clean clips: leftovers (the lines dropped from each note)", intro, items, rows)
