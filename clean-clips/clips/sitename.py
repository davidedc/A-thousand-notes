"""sitename: headings that end with the name of the site the page was on, as browsers title a page:
"How a Lathe Works - YouTube", "old-radio on Flickr - Photo Sharing!", "Graph theory - Wikipedia,
the free encyclopedia", "Posters | Pinterest". The site's name goes from the heading,
and from the label of the note's link card when that repeated the heading; the card still names the site
(its "· youtube.com"). A count of unread notifications before the title ("(270) …") and YouTube's play
sign ("▶ …") go too.

Tweet cards keep their form ("<author> on Twitter: “…”"): it is how the tweet cards in this vault are
named. A heading that would be left with nothing but punctuation, or a Reddit share with no post title
("From the woodworking community on Reddit"), stays as it is.

Every note changed is marked for a new name.
"""
import re

from .common import FOOTER_SEP, Result

SITES = (r"YouTube|Wikipedia, the free encyclopedia|Wikipedia|Wikimedia Commons|Flickr - Photo Sharing!?|Flickr"
         r"|Pinterest|Vimeo|GitHub|Stack Overflow|Medium|Hacker News|IMDb|Kickstarter|Reddit|Behance|Dribbble"
         r"|Instagram")
SUFFIX = re.compile(r"\s*(?:\s[-|–—·:]|\s?\||\son)\s+(?P<site>" + SITES + r")\s*$")
PREFIX = re.compile(r"^(?:\(\d{1,5}\+?\)\s+|▶\s*)+")
CARD = re.compile(r"^\*\*\[((?:[^\]\\]|\\.)*)\]\((\S+)\)\*\*(.*)$")


def new_heading(heading):
    h = PREFIX.sub("", heading)
    for _ in range(2):                                   # "… on Flickr - Photo Sharing!" or "… | Art | Pinterest"
        h = SUFFIX.sub("", h)
    if h == heading:                                     # no site's name, count or ▶: punctuation alone stays
        return None
    h = h.strip().rstrip(" |-–—·:").strip()
    if re.fullmatch(r"From the .{1,40} community", h):    # a Reddit share with no post title: nothing left to say
        return None
    return h if h != heading and re.search(r"[^\W_]", h) else None


def is_family(note):
    return bool(note.heading) and new_heading(note.heading) is not None


def extract(note):
    title = new_heading(note.heading)
    if not title:
        return None, "nothing to drop"
    lines = note.body.split("\n")
    lines[0] = f"# {title}"
    label_changed = False
    for i, l in enumerate(lines[1:6], 1):
        m = CARD.match(l.strip())
        if m:
            old = m.group(1).replace("\\[", "[").replace("\\]", "]")
            if old.strip() == note.heading.strip() or new_heading(old) == title:
                label = title.replace("[", "\\[").replace("]", "\\]")
                lines[i] = f"**[{label}]({m.group(2)})**{m.group(3)}"
                label_changed = True
            break
    body = "\n".join(lines)
    m = SUFFIX.search(PREFIX.sub("", note.heading))
    what = re.sub(r"Flickr.*", "Flickr", re.sub(r"Wikipedia.*", "Wikipedia", m.group("site"))) if m else "count or ▶ before the title"
    return Result(note.name, "sitename", what,
                  body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[f"heading: {note.heading[:90]} → {title[:90]}" + ("; the card's label too" if label_changed else "")],
                  rename=True), None
