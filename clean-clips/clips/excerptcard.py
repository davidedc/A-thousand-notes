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
  the work folder).

Notes listed in keep-as-is.txt are left alone.
"""
import re

from .common import FOOTER_SEP, Result, card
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
    if PRIVATE_HOST.match(url):
        return "a workplace tool, a calendar or an HR site"
    if any(re.search(r"(?i)\b" + re.escape(o) + r"\b", line + " " + h) for o in owners()):
        return "names you"
    return None


def is_family(note):
    return note.name not in keep_as_is() and why_not(note) is None


def extract(note):
    why = why_not(note)
    if why:
        return None, why
    line, url = the_parts(note)
    body = f"{note.body.split(chr(10), 1)[0]}\n\n{card(note.heading.strip(), url, quote_lines=[line])}\n"
    return Result(note.name, "excerptcard", "a card with its quote",
                  body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body, notes=[]), None
