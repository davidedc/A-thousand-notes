"""linkcard: notes that hold nothing but one link under their heading become a card, like the other link
notes in the vault:

    # A kettle that tweets when it boils
    **[A kettle that tweets when it boils](https://www.example.com/news/…)** · example.com

The card's label is the link's own words when they say more than an address ("www.example.com/news/…"), else
the heading (without the " · site" a heading made from an address ends with). Tasks (a heading starting DONE
or TODO) and headings that say nothing are left to other rules.
"""
import re

from .common import FOOTER_SEP, Result, card, domain
from .firstline import SAYS_NOTHING

ONE_LINK = re.compile(r"^(?:<?(https?://\S+?)>?|\[((?:[^\]\\]|\\.)*)\]\((https?://[^)\s]+)\))$")


def the_link(note):
    lines = [l.strip() for l in note.body.split("\n")[1:] if l.strip()]
    if len(lines) != 1:
        return None
    m = ONE_LINK.match(lines[0])
    if not m:
        return None
    url = m.group(1) or m.group(3)
    text = (m.group(2) or "").replace("\\[", "[").replace("\\]", "]").strip()
    address_like = re.match(r"(?:https?://|www\.)", text) or re.fullmatch(r"[\w-]+(?:\.[\w-]+)+(?:/\S*)?", text)
    return url, ("" if not text or address_like else text)


def is_family(note):
    h = note.heading.strip()
    return (bool(h) and not re.match(r"(?i)(?:DONE|TODO)\b", h) and not SAYS_NOTHING.match(h)
            and the_link(note) is not None)


def extract(note):
    url, text = the_link(note)
    label = text or re.sub(r"\s+·\s+" + re.escape(domain(url)) + r"$", "", note.heading.strip())
    body = f"{note.body.split(chr(10), 1)[0]}\n\n{card(label, url)}\n"
    return Result(note.name, "linkcard", "a card", body + FOOTER_SEP + note.footer if FOOTER_SEP in note.text else body,
                  notes=[]), None
