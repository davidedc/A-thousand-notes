"""fullheading: headings cut short when they were saved ("A long article title about some…", "… - a guide to
the..."), whose whole title is in the note itself: the label of its link card, a link's words or its first lines.
The heading takes the whole title, Markdown removed, when it starts with the cut heading and says more. A card's
or link's title over 160 characters is cut at a word again; a line of the owner's text is taken only up to 110
characters (a longer one is a sentence, not a title, and the heading stays).

A post quoted in its heading ("… on Instagram: "…"", "Someone: "…"") takes the whole post only when it fits in
160 characters (round 24); a longer one stays cut, and a tweet's heading ("<author> on Twitter: “…”") is cut by
design and stays. Headings that are an address stay. Every note changed is marked for a new name.
"""
import re

from .common import FOOTER_SEP, Result
from .firstline import plain

CUT = re.compile(r"\s*(?:\.\.\.|…)\s*$")
POST = re.compile(r"\bon (?:Twitter|X|Threads|Instagram|Mastodon|Bluesky|Facebook|Tumblr|LinkedIn)\b|:\s*[“\"]")
CARD = re.compile(r"^\*\*\[((?:[^\]\\]|\\.)*)\]\(\S+\)\*\*")
LINK_WORDS = re.compile(r"^\[((?:[^\]\\]|\\.)*)\]\([^)]*\)")


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("\\[", "[").replace("\\]", "]")
    return re.sub(r"\s+", " ", s).strip().lower()


TWEET = re.compile(r"\bon (?:Twitter|X)\b")


def stem_of(heading):
    h = heading.strip()
    if not CUT.search(h) or TWEET.search(h) or re.match(r"(?i)https?://|www\.", h):
        return None
    stem = CUT.sub("", h).rstrip(" -–—:,;")
    return stem if len(stem) >= 20 else None


def is_family(note):
    return bool(note.heading) and stem_of(note.heading) is not None


def candidates(note):
    for line in [l.strip() for l in note.body.split("\n")[1:] if l.strip()][:6]:
        m = CARD.match(line) or LINK_WORDS.match(line)
        if m:
            yield m.group(1).replace("\\[", "[").replace("\\]", "]").strip(), 160
        elif not line.startswith(("![", "[![", "**[")):    # a card's line is not the owner's
            yield plain(line), 110                     # the owner's own line: only when it reads as a title


def full_title(note):
    stem = stem_of(note.heading)
    for c, longest in candidates(note):
        c = re.sub(r"\s+", " ", c).strip()
        if norm(c).startswith(norm(stem)) and len(c) > len(stem) + 3:
            whole = CUT.sub("", c).strip() if CUT.search(c) else c
            if len(whole) <= len(stem) + 3:
                continue
            if len(c) > longest and longest < 160:
                continue
            if POST.search(stem) and (len(c) > 160 or longest < 160 or CUT.search(c)):
                continue                               # a post: whole, from its card, or it stays cut
            if len(c) > longest:
                c = c[:longest + 1]
                c = c[:c.rfind(" ")].rstrip(" ,;:-–—") + "…"
            return c.rstrip(".") if not c.endswith("...") else c
    return None


def extract(note):
    title = full_title(note)
    if not title:
        return None, "the whole title is not in the note"
    if title == note.heading.strip():
        return None, "already as whole as it is kept"
    lines = note.body.split("\n")
    lines[0] = f"# {title}"
    body = "\n".join(lines)
    return Result(note.name, "fullheading", "the whole title", body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[f"heading: {note.heading[:100]} → {title[:160]}"], rename=True), None


def review_page(items, intro):
    from .review import headings_page
    return headings_page("Clean clips: fullheading", intro, items)
