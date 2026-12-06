"""leftovers: small remains of a page, outside code, in any note:

- an empty list item, a line that is only "*" or "-" (its link or picture was dropped, here or by the page's
  own clipper); a "-" right under a line of text stays, as it may underline a heading;
- "[]" at the end of a heading, what is left of a wiki's "[edit]" link ("## See also[]");
- what Google Reader added to an item it e-mailed: "Sent to you by <name> via Google Reader:", and
  "Things you can do from here:" with its two links to Google Reader;
- a "Read more", "Continue reading", "Read the full story" line whose link the note already has elsewhere (its
  card, its source address), or with no link left at all ("Read more…"). One that is the note's only link to
  the rest of the article stays, and so does a sentence ("Read more about the method here: …").

- an empty numbered item ("1." alone, before a picture, a list or a heading; before a line of text it is a
  ranking and stays), and a line that is only "•", "|" or "#";
- a heading inside a note that says nothing ("# Screen clip", "# Untitled Quick Note"), kept from notes Evernote
  merged: a section break ("- - - -") in its place, or nothing when it starts or ends the text;
- a page's markers and counters: "_Page 2_", a share counter ("8k" over "SHARES"), "See it on Scoop.it, via …";
- Evernote's "**Author:**" line when it names you (your names are in owner-names.txt in the work folder);
- a picture shown a second time in the same note, on a line of its own, and a card (its picture and its title
  line) the note already shows above.

Notes listed in keep-as-is.txt are left alone.
"""
import re

from .common import PICTURE, WORK, Result, picture_path
from .furniture import keep_as_is

EMPTY_ITEM = re.compile(r"^\s*[*-]\s*$")
EDIT_BRACKETS = re.compile(r"^(#{1,6} .*?\S)\s*\[\]\s*$")
READER_SENT = re.compile(r"^(?:#{1,6} )?(?:\*\*)?Sent to you by .{1,60} via Google Reader:?(?:\*\*)?\s*$", re.I)
READER_THINGS = re.compile(r"^(?:#{1,6} )?(?:\*\*)?Things you can do from here:?(?:\*\*)?\s*$", re.I)
READER_LINK = re.compile(r"^\s*[*-] .*\]\(https?://www\.google\.com/reader/")
READ_MORE = re.compile(r"^\s*(?:[*-] )?\[?(?:read more|continue reading|read the full (?:story|article|post)|read the rest"
                       r"|view (?:the )?(?:full|original) (?:post|article)|read the original)(?: of this (?:story|post|article))?\b", re.I)
LINK = re.compile(r"\[(?:[^\[\]]|\[[^\]]*\])*\]\(([^)\s]+)\)")
EMPTY_NUMBER = re.compile(r"^\s*\d{1,3}\.\s*$")
LONE_MARK = re.compile(r"^(?:•|\||#{1,6})$")
INNER_HEADING = re.compile(r"^#{1,6} (?:Untitled(?: Quick)?(?: Note)?|Screen ?clip|Snapshot|New Note)$", re.I)
RULE_LINE = re.compile(r"^(?:- - - -|---+|\*\*\*+|___+|\* \* \*)$")
PAGE_MARK = re.compile(r"^_Page \d{1,3}_$")
COUNT = re.compile(r"^\d+(?:[.,]\d+)?[kKmM]?$")
SCOOPIT = re.compile(r"^\[See it on Scoop\.it\]\(")
AUTHOR = re.compile(r"^\*\*Author:\*\*\s*(.+?)\s*$")
PIC_LINE = re.compile(r"^(?:\[!\[[^\]]*\]\(([^)\s]+)\)\]\([^)]*\)|!\[[^\]]*\]\(([^)\s]+)\))$")
_owners = None


def owners():
    """Your own names, one a line, from owner-names.txt in the work folder: an Evernote "Author:" line that
    names you says nothing."""
    global _owners
    if _owners is None:
        f = WORK / "owner-names.txt"
        _owners = {l.strip().lower() for l in f.read_text(encoding="utf-8").splitlines() if l.strip()} if f.exists() else set()
    return _owners


def next_kind(lines, i):
    nb = next((x.strip() for x in lines[i + 1:] if x.strip()), "")
    if not nb:
        return "end"
    if nb.startswith(("![", "[![", "#")) or re.match(r"(?:[*-]|\d+\.) |\d{1,3}\.$", nb):
        return "structure"
    return "text"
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
    things, seen, cards = None, set(), set()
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
        elif EMPTY_NUMBER.match(l) and next_kind(lines, i) != "text":
            marks[i] = "empty list item"            # "2." before a line of text is a ranking: it stays
        elif LONE_MARK.match(s):
            marks[i] = "lone mark"
        elif INNER_HEADING.match(s):
            before = [x.strip() for x in lines[1:i] if x.strip() and j_ok(x)]
            if before and not RULE_LINE.match(prev.strip()) and next_kind(lines, i) != "end":
                new[i] = "- - - -"                  # it parted notes Evernote merged: a section break
            marks[i] = "heading that says nothing"
        elif PAGE_MARK.match(s):
            marks[i] = "page marker"
        elif s == "SHARES":
            marks[i] = "share counter"
            j = next((j for j in range(i - 1, 0, -1) if lines[j].strip()), None)
            if j is not None and COUNT.match(lines[j].strip()):
                marks[j] = "share counter"
        elif SCOOPIT.match(s):
            marks[i] = "Scoop.it"
        elif AUTHOR.match(s) and AUTHOR.match(s).group(1).lower() in owners():
            marks[i] = "author line (you)"
        if i not in marks and PIC_LINE.match(s):
            m = PIC_LINE.match(s)
            rel = picture_path(m.group(1) or m.group(2))
            card_next = i + 1 < len(lines) and lines[i + 1].lstrip().startswith("**[")
            if card_next:                                 # a card's picture goes with its card
                key = (s, lines[i + 1].strip())
                if key in cards:
                    marks[i] = marks[i + 1] = "card repeated"
                cards.add(key)
            elif rel and rel in seen:
                marks[i] = "picture repeated"
        for ref in PICTURE.findall(l):
            r = picture_path(ref)
            if r:
                seen.add(r)
    return lines, marks, new


def j_ok(line):
    return not RULE_LINE.match(line.strip())


def is_family(note):
    if note.name in keep_as_is():
        return False
    b = note.body
    if not re.search(r"(?m)^\s*[*-]\s*$|^\s*\d{1,3}\.\s*$|^(?:•|\||#{1,6})$|\[\]\s*$|Google Reader|Things you can do|"
                     r"(?i:read more|continue reading|read the|view (?:the )?(?:full|original))|^#{1,6} (?i:untitled|screen ?clip|snapshot|new note)"
                     r"|^_Page \d|^SHARES$|Scoop\.it|^\*\*Author:\*\*|!\[", b, re.M):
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
