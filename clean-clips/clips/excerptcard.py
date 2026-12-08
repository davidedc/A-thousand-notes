"""excerptcard: bookmarks saved with a sentence of the page: a heading, one line of the page's text, and the
page's bare address. They become a card like the other link notes, with the sentence quoted under it:

    # A kettle that tweets when it boils
    **[A kettle that tweets when it boils](https://www.example.com/news/…)** · example.com
    > The kettle posts a message each time the water reaches 100 degrees.

The card's label is the heading. A note stays as it is when the line may not be the page's own words:

- a task (a heading starting DONE or TODO) or a note with a "…ToDo" tag;
- a line of under four words ("Garden ideas", a name), the heading said again, a line that starts the
  heading, or one that starts with a heading of 40 or more characters (the heading is the quote, cut short);
- a line that is markup or an address ("# …", "<div>…", "- [ ] …", "* …", "1. …", "> …", "http…"), or says
  "copyright";
- a page on a workplace tool, a calendar or an HR site, or a line with your own name in it (owner-names.txt in
  the work folder);
- a line in the first person ("I think…", "my…"), one that starts with a small letter, ends with ":" or holds
  an address (round 26): your own words, not the page's.

Bookmarks saved with a share button say their address twice (round 26): a picture of the page, its address,
a line of the page (its description) and the address again at the end:

    # A kettle that tweets when it boils
    ![](assets/A-kettle-that-tweets-when-it-boils/image_1.png)
    <https://www.example.com/news/kettle>
    The kettle posts a message each time the water reaches 100 degrees.
    https://www.example.com/news/kettle

They become a card the same way, with the picture over it and the line quoted; a bookmark with only its address,
twice, becomes a card alone. Lines above the picture (a line of your own, a picture's description) stay as they
are, above the card. When the bookmark holds more (several pictures, a longer text), or its line is one that stays
as it is (above), or it is a task, only the first saying of the address goes. A note on a workplace tool or one
that names you is left alone.

Notes listed in keep-as-is.txt are left alone.
"""
import re

from .common import FOOTER_SEP, Result, card, picture_path
from .firstline import SAYS_NOTHING
from .furniture import keep_as_is
from .leftovers import owners

BARE = re.compile(r"^<?(https?://\S+?)>?$")
MARKUP = re.compile(r"^(?:#|<|- |\* |\d{1,3}[.)] |>|https?://|\[|!\[|_\*)")
PRIVATE_HOST = re.compile(r"(?i)^https?://(?:[\w-]+\.)*(?:calendar\.google\.com|docs\.google\.com|drive\.google\.com"
                          r"|mail\.google\.com|[\w-]*hr\.(?:com|io)|workday\.com|personio\.\w+|hibob\.com|atlassian\.net"
                          r"|slack\.com|jira\.[\w.-]+|[\w-]*jira[\w-]*\.[\w.]+)/")


def the_parts(note):
    lines = [l.strip() for l in note.body.split("\n")[1:] if l.strip()]
    if len(lines) != 2 or "](" in "".join(lines):
        return None
    m = BARE.match(lines[1])
    return (lines[0], m.group(1)) if m else None


def flat(s):
    return re.sub(r"[^\w]+", " ", s.lower()).strip()


def why_not(note):
    parts = the_parts(note)
    if not parts:
        return "not a heading, a line and an address"
    line, url = parts
    h = note.heading.strip()
    if not h or SAYS_NOTHING.match(h) or re.match(r"(?i)(?:DONE|TODO)\b", h):
        return "a task, or a heading that says nothing"
    if any(re.search(r"(?i)todo", t) for t in note.tags()):
        return "tagged as a task"
    if len(line.split()) < 4:
        return "a line of a few words"
    fl, fh = flat(line), flat(h)
    if fl == fh or fh.startswith(fl[:40]) or (len(fh) >= 40 and fl.startswith(fh[:40])):
        return "the heading said again"
    if MARKUP.match(line) or re.search(r"(?i)copyright|\(c\)|©", line):
        return "markup, an address or a notice"
    if owner_like(line):
        return "your own words"
    if PRIVATE_HOST.match(url):
        return "a workplace tool, a calendar or an HR site"
    if any(re.search(r"(?i)\b" + re.escape(o) + r"\b", line + " " + h) for o in owners()):
        return "names you"
    return None


FIRST_PERSON = re.compile(r"(?i)(?:^|[\s(\"\u201c])(?:i|i'm|i've|i'd|i'll|i\u2019m|i\u2019ve|i\u2019d|i\u2019ll|my|me|mine|myself)\b(?![.\-/])")


def owner_like(line):
    """A line that reads as the owner's own note rather than the page's text."""
    return bool(FIRST_PERSON.search(line) or re.match(r"[a-z]", line) or line.rstrip().endswith(":")
                or re.search(r"https?://|www\.", line))


PICTURE_LINE = re.compile(r"^(?:\[\s*)?!\[[^\]]*\]\(<?([^)>\s]+)>?\)(?:\s*\]\([^)\s]+\))?$")


def same_address(a, b):
    return a.rstrip("/") == b.rstrip("/")


def twice(note):
    """(the body's lines, indexes of lines that say the address the note ends with once more, alone, that address)."""
    raw = note.body.split("\n")
    filled = [i for i, l in enumerate(raw) if l.strip()]
    if len(filled) < 3:
        return raw, [], None
    m = BARE.match(raw[filled[-1]].strip())
    if not m:
        return raw, [], None
    url = m.group(1)
    again = [i for i in filled[1:-1] if BARE.match(raw[i].strip()) and same_address(BARE.match(raw[i].strip()).group(1), url)]
    return raw, again, url


def shared_parts(note, raw, again, url):
    """(index where the card goes, the picture's path or None, the page's line or None) of a bookmark saved with a
    share button: [lines of its own] [one picture] <address> [one line of the page] address; else None."""
    if len(again) != 1:
        return None
    a = again[0]
    after = [l.strip() for l in raw[a + 1:] if l.strip()][:-1]
    if len(after) > 1:
        return None
    before = [i for i in range(1, a) if raw[i].strip()]
    start, picture = a, None
    if before and PICTURE_LINE.match(raw[before[-1]].strip()):
        rel = picture_path(PICTURE_LINE.match(raw[before[-1]].strip()).group(1))
        if rel:
            start, picture = before[-1], rel
            before = before[:-1]
    if len(before) > 3 or any(BARE.match(raw[i].strip()) or PICTURE_LINE.match(raw[i].strip()) for i in before):
        return None                                  # the card must stay near the top, where it names the source
    line = after[0] if after else None
    h = note.heading.strip()
    if not h or SAYS_NOTHING.match(h) or re.match(r"(?i)(?:DONE|TODO)\b", h) or any(re.search(r"(?i)todo", t) for t in note.tags()):
        return None
    if line is not None:
        fl, fh = flat(line), flat(h)
        if (len(line.split()) < 4 or fl == fh or fh.startswith(fl[:40]) or (len(fh) >= 40 and fl.startswith(fh[:40]))
                or MARKUP.match(line) or re.search(r"(?i)copyright|\(c\)|\u00a9", line) or owner_like(line)):
            return None
    return start, picture, line


def left_alone(note, url):
    text = note.body
    return bool(PRIVATE_HOST.match(url)) or any(re.search(r"(?i)\b" + re.escape(o) + r"\b", text) for o in owners())


def shared_change(note):
    """(new body, what) for a bookmark that says its address twice, else (None, why)."""
    if note.name in keep_as_is():
        return None, "kept as it is"
    raw, again, url = twice(note)
    if not again:
        return None, "the address is said once"
    if left_alone(note, url):
        return None, "a workplace tool, or names you"
    parts = shared_parts(note, raw, again, url)
    if parts:
        start, picture, line = parts
        head = [l for l in raw[:start]]
        while len(head) > 1 and not head[-1].strip():
            head.pop()
        new = "\n".join(head) + "\n\n" + card(note.heading.strip(), url, picture=picture,
                                               quote_lines=[line] if line else ()) + "\n"
        return new, "a card" + (" with its picture" if picture else "") + (" and its quote" if line else "")
    out = []
    for i, l in enumerate(raw):
        if i in again or (not l.strip() and out and not out[-1].strip() and (i - 1 in again or i + 1 in again)):
            continue
        out.append(l)
    return "\n".join(out), "the address said once"


def is_family(note):
    if note.name in keep_as_is():
        return False
    return why_not(note) is None or shared_change(note)[0] is not None


def extract(note):
    why = why_not(note)
    if why:
        body, what = shared_change(note)
        if body is None:
            return None, why
        return Result(note.name, "excerptcard", what,
                      body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                      notes=[]), None
    line, url = the_parts(note)
    body = f"{note.body.split(chr(10), 1)[0]}\n\n{card(note.heading.strip(), url, quote_lines=[line])}\n"
    return Result(note.name, "excerptcard", "a card with its quote",
                  body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body, notes=[]), None
